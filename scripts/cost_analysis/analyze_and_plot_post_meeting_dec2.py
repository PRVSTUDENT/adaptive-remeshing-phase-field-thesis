#!/usr/bin/env python3
"""Analyze Case 3 sensitivity (w_half=1.5 mm vs 1.0 mm) and Case 5 RIKS vs Method C."""
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 10.5,
    "axes.labelsize": 11.5,
    "axes.titlesize": 12.5,
    "xtick.labelsize": 10.0,
    "ytick.labelsize": 10.0,
    "legend.fontsize": 9.3,
    "figure.titlesize": 14.0,
    "grid.alpha": 0.35,
})

ROOT = Path(".")
C3_BUNDLE = ROOT / "results/validation/post_meeting_dec2/case3_sensitivity_w15_vs_w10_bundle.json"
C5_BUNDLE = ROOT / "results/validation/normal_baseline_resolution/case5_riks_vs_method_c_bundle.json"


def inspect_and_write_case3():
    c3 = json.loads(C3_BUNDLE.read_text(encoding="utf-8"))
    w15 = c3["w15_sensitivity_1425369_plus_1425778"]
    w10 = c3["w10_baseline_1425070"]

    print("=== CASE 3 SENSITIVITY (w15 vs w10) ===")
    for name, d in [("w10_1425070", w10), ("w15_1425369+1425778", w15)]:
        cyc = d["per_cycle_metrics"]
        # Second-ligament peak (Cycle >= 14)
        lig2 = [r for r in cyc if r["cycle"] >= 14 and r["peak_rf2_kn"] is not None]
        lig2_pk = max(lig2, key=lambda r: r["peak_rf2_kn"])
        # First cycle reaching tip_x >= 65.0 or RF2 < 5% peak (0.2166 kN)
        sev_rf_cyc = next((r for r in cyc if r["terminal_rf2_kn"] is not None and r["terminal_rf2_kn"] < 0.05 * d["peak_rf2_kn"]), None)
        sev_tip_cyc = next((r for r in cyc if r["tip_x_mm"] is not None and r["tip_x_mm"] >= 64.99), None)
        # Hole plateau break (last cycle with tip_x < 44.0)
        hole_cyc = [r for r in cyc if r["tip_x_mm"] is not None and r["tip_x_mm"] < 44.0]
        last_hole = hole_cyc[-1] if hole_cyc else None
        # Mean elements
        mean_el = sum(r["physical_elements"] for r in cyc) / float(len(cyc))
        print(f"\n[{name}]")
        print(f"  Solver wall: {d['solver_wall_time_s']:.1f} s ({d['solver_wall_time_s']/3600:.2f} h) | CPU: {d['solver_cpu_time_s']:.1f} s")
        print(f"  C0-27 wall: {d['solver_wall_c0_27_s']:.1f} s | C28-60 wall: {d['solver_wall_c28_60_s']:.1f} s")
        print(f"  Incs: {d['total_increments']} | Cutbacks: {d['total_cutbacks']} | STA Iters: {d['total_sta_iters']} | MSG Iters: {d['total_msg_iters']}")
        print(f"  Elems: init={d['initial_elements']}, peak={d['peak_elements']}, term={d['terminal_elements']}, mean={mean_el:.1f}, peak_DOFs={d['peak_active_dofs']}")
        print(f"  Peak RF2: {d['peak_rf2_kn']:.6f} kN @ u2={d['peak_rf2_u2_mm']:.6f} mm")
        print(f"  Term RF2: {d['terminal_rf2_kn']:.6f} kN ({d['terminal_rf2_pct_of_peak']:.4f}% peak, drop {d['load_drop_pct']:.4f}%) @ u2={d['terminal_displacement_mm']:.6f} mm")
        print(f"  Term tip: ({d['terminal_tip_x_mm']:.4f}, {d['terminal_tip_y_mm']:.4f}) mm")
        print(f"  Last hole-plateau cycle (<44 mm): Cycle {last_hole['cycle']} (tip_x={last_hole['tip_x_mm']:.3f}, wall={last_hole['wall_time_s']:.1f}s)")
        print(f"  2nd-lig peak: Cycle {lig2_pk['cycle']}, peak_rf2={lig2_pk['peak_rf2_kn']:.6f} kN @ term_u2={lig2_pk['terminal_u2_mm']:.6f} mm")
        print(f"  First RF2<5% peak: Cycle {sev_rf_cyc['cycle']} (RF2={sev_rf_cyc['terminal_rf2_kn']:.6f}, u2={sev_rf_cyc['terminal_u2_mm']:.6f})")
        print(f"  First tip>=65 mm: Cycle {sev_tip_cyc['cycle']} (tip=({sev_tip_cyc['tip_x_mm']:.4f},{sev_tip_cyc['tip_y_mm']:.4f}))")
        print(f"  Gates overall: {d['force_continuity_gates_passed']}/{d['force_continuity_gates_evaluated']} ({d['force_continuity_pass_rate_pct']}%) | C1-21 pre-sev: {d['pre_severance_c1_21_passed']}/{d['pre_severance_c1_21_total']}")
        # Failed gates list
        failed = [r["gate"] for r in cyc if r["gate"] and not r["gate"]["passed"]]
        print(f"  Failed gates count={len(failed)}, cycles={[g['cycle'] for g in failed[:10]]}{'...' if len(failed)>10 else ''}")
        for g in failed[:6]:
            print(f"    Cyc {g['cycle']}: donor={g['donor_term_rf2_kn']} -> step1={g['step1_reequilibration_rf2_kn']} ({g['delta_pct']}%)")
        c2_27 = [r["gate"] for r in cyc if r["gate"] and 2 <= r["cycle"] <= 27]
        c2_27_pass = sum(1 for g in c2_27 if g["passed"])
        c2_27_max = max(c2_27, key=lambda g: abs(g["delta_pct"])) if c2_27 else None
        print(f"  Cycles 2-27 pass: {c2_27_pass}/{len(c2_27)}, max |delta|={c2_27_max['delta_pct'] if c2_27_max else None}% (Cyc {c2_27_max['cycle'] if c2_27_max else None})")

    # Compare Cycle 0-27 vs 28-60 differences
    print("\n--- Notable cycles (w10 vs w15) ---")
    for r10, r15 in zip(w10["per_cycle_metrics"], w15["per_cycle_metrics"]):
        if r10["cycle"] in (0, 1, 8, 9, 10, 11, 12, 13, 14, 15, 21, 22, 24, 27, 28, 29, 30, 60):
            g10 = r10["gate"]["delta_pct"] if r10["gate"] else 0.0
            g15 = r15["gate"]["delta_pct"] if r15["gate"] else 0.0
            print(
                f"  Cyc {r10['cycle']:2d}: w10(el={r10['physical_elements']:5d}, wall={r10['wall_time_s']:7.1f}s, u2={r10['terminal_u2_mm']:.4f}, RF2={r10['terminal_rf2_kn']:.4f}, tip_x={r10['tip_x_mm']:.2f}, g={g10:6.2f}%) | "
                f"w15(el={r15['physical_elements']:5d}, wall={r15['wall_time_s']:7.1f}s, u2={r15['terminal_u2_mm']:.4f}, RF2={r15['terminal_rf2_kn']:.4f}, tip_x={r15['tip_x_mm']:.2f}, g={g15:6.2f}%)"
            )

    # Write standardized metrics JSON & CSV for Case 3 w_half=1.5 mm
    w15_summary = {k: v for k, v in w15.items() if k != "rf_curve_points"}
    w15_summary["pbs_jobs"] = {
        "cycles_0_to_27_job_id": "1425369.mmaster02",
        "cycles_0_to_27_pbs_walltime": "49:42:52",
        "cycles_0_to_27_pbs_walltime_s": 49 * 3600 + 42 * 60 + 52,
        "cycles_0_to_27_pbs_cput": "49:15:41",
        "cycles_0_to_27_pbs_cput_s": 49 * 3600 + 15 * 60 + 41,
        "cycles_28_to_60_resume_job_id": "1425778.mmaster02",
        "cycles_28_to_60_pbs_walltime": "02:47:54",
        "cycles_28_to_60_pbs_walltime_s": 2 * 3600 + 47 * 60 + 54,
        "cycles_28_to_60_pbs_cput": "02:40:37",
        "cycles_28_to_60_pbs_cput_s": 2 * 3600 + 40 * 60 + 37,
        "combined_pbs_walltime_s": (49 * 3600 + 42 * 60 + 52) + (2 * 3600 + 47 * 60 + 54),
        "combined_pbs_cput_s": (49 * 3600 + 15 * 60 + 41) + (2 * 3600 + 40 * 60 + 37),
    }
    out_json = ROOT / "results/validation/post_meeting_dec2/case3_sensitivity_w15_metrics.json"
    out_json.write_text(json.dumps(w15_summary, indent=2), encoding="utf-8")

    out_csv = ROOT / "results/validation/post_meeting_dec2/case3_sensitivity_w15_metrics.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["metric", "w10_baseline_1425070", "w15_sensitivity_1425369_1425778"])
        rows = [
            ("total_cycles", w10["total_cycles"], w15["total_cycles"]),
            ("solver_wall_time_s", w10["solver_wall_time_s"], w15["solver_wall_time_s"]),
            ("solver_cpu_time_s", w10["solver_cpu_time_s"], w15["solver_cpu_time_s"]),
            ("pbs_wall_time_s", 79284.0, w15_summary["pbs_jobs"]["combined_pbs_walltime_s"]),
            ("total_converged_increments", w10["total_increments"], w15["total_increments"]),
            ("total_cutbacks", w10["total_cutbacks"], w15["total_cutbacks"]),
            ("total_sta_iters", w10["total_sta_iters"], w15["total_sta_iters"]),
            ("total_msg_iters", w10["total_msg_iters"], w15["total_msg_iters"]),
            ("peak_memory_mb", w10["peak_memory_mb"], w15["peak_memory_mb"]),
            ("initial_elements", w10["initial_elements"], w15["initial_elements"]),
            ("peak_elements", w10["peak_elements"], w15["peak_elements"]),
            ("terminal_elements", w10["terminal_elements"], w15["terminal_elements"]),
            ("peak_active_dofs", w10["peak_active_dofs"], w15["peak_active_dofs"]),
            ("peak_rf2_kn", w10["peak_rf2_kn"], w15["peak_rf2_kn"]),
            ("terminal_rf2_kn", w10["terminal_rf2_kn"], w15["terminal_rf2_kn"]),
            ("terminal_rf2_pct_of_peak", w10["terminal_rf2_pct_of_peak"], w15["terminal_rf2_pct_of_peak"]),
            ("terminal_displacement_mm", w10["terminal_displacement_mm"], w15["terminal_displacement_mm"]),
            ("terminal_tip_x_mm", w10["terminal_tip_x_mm"], w15["terminal_tip_x_mm"]),
            ("terminal_tip_y_mm", w10["terminal_tip_y_mm"], round(w15["terminal_tip_y_mm"], 4)),
            ("force_continuity_gates_passed", w10["force_continuity_gates_passed"], w15["force_continuity_gates_passed"]),
            ("force_continuity_gates_evaluated", w10["force_continuity_gates_evaluated"], w15["force_continuity_gates_evaluated"]),
            ("pre_severance_c1_21_passed", w10["pre_severance_c1_21_passed"], w15["pre_severance_c1_21_passed"]),
            ("damage_monotonicity_pass", w10["damage_monotonicity_pass"], w15["damage_monotonicity_pass"]),
        ]
        w.writerows(rows)

    # Render Figure: Case 3 w_half=1.5 mm vs 1.0 mm comparison
    fig = plt.figure(figsize=(15.5, 11.0), dpi=180, facecolor="white")
    gs = GridSpec(3, 2, height_ratios=[1.0, 1.0, 0.25], hspace=0.34, wspace=0.22,
                  left=0.065, right=0.975, top=0.915, bottom=0.04)
    fig.suptitle(
        "Case 3 Refinement-Zone Sensitivity: Baseline ($w_{\\mathrm{half}} = 1.0$ mm, Job 1425070) vs Expanded Band ($w_{\\mathrm{half}} = 1.5$ mm, Jobs 1425369 + 1425778)",
        fontsize=13.5, weight="bold", color="#14283c"
    )

    pts10 = np.array(w10["rf_curve_points"])
    pts15 = np.array(w15["rf_curve_points"])

    # (a) Load-Displacement
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.plot(pts10[:, 0], pts10[:, 1], color="#0f4c81", lw=2.1, label="Baseline $w_{\\mathrm{half}}=1.0$ mm (1425070)")
    ax1.plot(pts15[:, 0], pts15[:, 1], color="#c0392b", lw=1.7, ls="--", label="Expanded $w_{\\mathrm{half}}=1.5$ mm (1425369 + 1425778)")
    ax1.axvline(0.258518, color="#7f8c8d", ls=":", lw=1.3, label="Resume boundary (Cyc 27, $u_2=0.2585$ mm)")
    ax1.set_xlim(0.0, 0.295)
    ax1.set_ylim(-0.05, 4.65)
    ax1.set_xlabel("Displacement $u_2$ (mm)", weight="bold")
    ax1.set_ylabel("Reaction Force $\\mathrm{RF}_2$ (kN)", weight="bold")
    ax1.set_title("(a) Load-Displacement Response (Origin to Severance)", weight="bold")
    ax1.grid(True)
    ax1.legend(loc="upper right", framealpha=0.92)

    # (b) Element Count & Peak DOFs
    ax2 = fig.add_subplot(gs[0, 1])
    cyc_ids = [r["cycle"] for r in w10["per_cycle_metrics"]]
    el10 = [r["physical_elements"] / 1000.0 for r in w10["per_cycle_metrics"]]
    el15 = [r["physical_elements"] / 1000.0 for r in w15["per_cycle_metrics"]]
    ax2.plot(cyc_ids, el10, color="#0f4c81", lw=2.0, marker="o", markersize=2.8, label="$w_{\\mathrm{half}}=1.0$ mm (peak 26,611)")
    ax2.plot(cyc_ids, el15, color="#c0392b", lw=2.0, marker="s", markersize=2.8, ls="--", label="$w_{\\mathrm{half}}=1.5$ mm (peak 30,522)")
    ax2.axvline(27.5, color="#7f8c8d", ls=":", lw=1.3, label="Resume (Cycle 28: $x_{\\max}=65.0$ mm snap)")
    ax2.set_xlim(-1, 61)
    ax2.set_ylim(0, 34.5)
    ax2.set_xlabel("Adaptive Cycle $k$", weight="bold")
    ax2.set_ylabel("Physical Elements ($\\times 10^3$)", weight="bold")
    ax2.set_title("(b) Adaptive Mesh Size Evolution (+14.7% Peak Elements)", weight="bold")
    ax2.grid(True)
    ax2.legend(loc="lower right", framealpha=0.92)

    # (c) Crack Tip x-coordinate vs Cycle
    ax3 = fig.add_subplot(gs[1, 0])
    tx10 = [r["tip_x_mm"] for r in w10["per_cycle_metrics"]]
    tx15 = [r["tip_x_mm"] for r in w15["per_cycle_metrics"]]
    ax3.plot(cyc_ids, tx10, color="#0f4c81", lw=2.0, label="$w_{\\mathrm{half}}=1.0$ mm (tip=65.0 mm @ Cyc 22)")
    ax3.plot(cyc_ids, tx15, color="#c0392b", lw=2.0, ls="--", label="$w_{\\mathrm{half}}=1.5$ mm (tip=65.0 mm @ Cyc 29)")
    ax3.axhline(44.0, color="#27ae60", ls="-.", lw=1.2, alpha=0.8, label="Central hole far edge ($x=44.0$ mm)")
    ax3.axhline(65.0, color="#34495e", ls=":", lw=1.2, alpha=0.8, label="Right plate edge ($x=65.0$ mm)")
    ax3.set_xlim(-1, 61)
    ax3.set_ylim(8, 68)
    ax3.set_xlabel("Adaptive Cycle $k$", weight="bold")
    ax3.set_ylabel("Crack Tip $x_{\\mathrm{tip}}$ (mm)", weight="bold")
    ax3.set_title("(c) Crack-Tip Progression & Right-Edge Severance", weight="bold")
    ax3.grid(True)
    ax3.legend(loc="lower right", framealpha=0.92)

    # (d) Pre-Rupture Continuity Gate & Cumulative Wall Time
    ax4 = fig.add_subplot(gs[1, 1])
    cum10 = np.cumsum([r["wall_time_s"] for r in w10["per_cycle_metrics"]]) / 3600.0
    cum15 = np.cumsum([r["wall_time_s"] for r in w15["per_cycle_metrics"]]) / 3600.0
    ax4.plot(cyc_ids, cum10, color="#0f4c81", lw=2.2, label="$w_{\\mathrm{half}}=1.0$ mm: 20.26 h (72,944 s)")
    ax4.plot(cyc_ids, cum15, color="#c0392b", lw=2.2, ls="--", label="$w_{\\mathrm{half}}=1.5$ mm: 49.73 h (179,029 s)")
    ax4.axvline(13.0, color="#e67e22", ls=":", lw=1.3, label="Hole plateau cleared (Cycle 13)")
    ax4.set_xlim(-1, 61)
    ax4.set_ylim(0, 54)
    ax4.set_xlabel("Adaptive Cycle $k$", weight="bold")
    ax4.set_ylabel("Cumulative Solver Wall Time (hours)", weight="bold")
    ax4.set_title("(d) Cumulative Solver Wall-Clock Cost (2.45$\\times$ Higher for +50% Width)", weight="bold")
    ax4.grid(True)
    ax4.legend(loc="lower right", framealpha=0.92)

    # Summary banner card (wrapped cleanly inside margins)
    ax_txt = fig.add_subplot(gs[2, :])
    ax_txt.axis("off")
    banner = (
        f"60-Cycle Metrics (1 CPU, 8 GB, Frozen UEL CE8D5EDC):  "
        f"Peak RF2 = {w10['peak_rf2_kn']:.6f} kN (w1.0) vs {w15['peak_rf2_kn']:.6f} kN (w1.5, 0.000% diff)\n"
        f"Terminal Severance:  w1.0 u2={w10['terminal_displacement_mm']:.6f} mm, RF2={w10['terminal_rf2_kn']:.6f} kN (99.96% drop)   |   "
        f"w1.5 u2={w15['terminal_displacement_mm']:.6f} mm, RF2={w15['terminal_rf2_kn']:.6f} kN (99.97% drop, tip=65.00 mm)\n"
        f"Mesh & Cost:  Peak Elems 26,611 vs 30,522 (+14.7%)   |   Peak DOFs 79,697 vs 91,334 (+14.6%)   |   "
        f"Solver Wall 72,944 s (20.26 h) vs 179,029 s (49.73 h, 2.45x)   |   Resume 1425778 (Cyc 28-60): 3,400 s solver wall"
    )
    ax_txt.text(
        0.5, 0.5, banner, ha="center", va="center", fontsize=9.4, linespacing=1.35,
        bbox=dict(boxstyle="round,pad=0.55", facecolor="#f4f7fa", edgecolor="#2c3e50", lw=1.2)
    )

    out_fig = ROOT / "results/figures/fig_case3_sensitivity_w15_vs_w10.png"
    out_fig.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_fig, dpi=180)
    plt.close(fig)
    print("\nWrote Case 3 figure:", out_fig)
    return w15_summary


def inspect_and_write_case5():
    c5 = json.loads(C5_BUNDLE.read_text(encoding="utf-8"))
    riks = c5["case5_normal_riks_1425705"]
    stat = c5["case5_normal_static_1425228"]
    mc = c5["case5_method_c_1425158"]

    r_dat = riks["dat"]
    s_dat = stat["dat"]
    r_pk = r_dat["peak_rf2_kn"]
    r_term = r_dat["terminal_rf2_kn"]
    r_pct = (r_term / r_pk) * 100.0
    mc_pk = 0.74582511
    mc_term = 0.1422984
    mc_wall = 791.3
    mc_cpu = 741.0
    r_wall = riks["msg"]["wall_time_s"]
    r_cpu = riks["msg"]["cpu_time_s"]

    print("\n=== CASE 5 RIKS (1425705) vs STATIC (1425228) vs METHOD C (1425158) ===")
    print(f"RIKS 1425705: peak_rf2={r_pk:.6f} kN @ u2={r_dat['peak_u2_mm']:.6f} mm | term_rf2={r_term:.6f} kN ({r_pct:.4f}% peak, drop {100-r_pct:.4f}%) @ u2={r_dat['terminal_u2_mm']:.6f} mm")
    print(f"  Solver wall={r_wall:.1f} s ({r_wall/3600:.2f} h), CPU={r_cpu:.1f} s | PBS wall=28646 s (07:57:26), PBS CPU=28439 s (07:53:59)")
    print(f"  STA: conv_incs={riks['sta']['converged_incs']} (Step1={riks['sta']['step_conv']['1']}, Step2={riks['sta']['step_conv']['2']}), cutbacks={riks['sta']['cutbacks']}, attempts={riks['sta']['attempts']}, iters={riks['sta']['sta_total_iters']}, neg_dlpf={riks['sta']['riks_neg_dlpf_count']}, u2_reversals={r_dat['u2_reversals_snapback_count']}")
    print(f"  Peak diff RIKS vs Method C: {(r_pk - mc_pk)/mc_pk*100:.4f}% (RIKS {r_pk:.6f} vs MC {mc_pk:.6f})")
    print(f"  Peak diff RIKS vs STATIC 1425228: {(r_pk - s_dat['peak_rf2_kn'])/s_dat['peak_rf2_kn']*100:.4f}% (RIKS {r_pk:.6f} vs STATIC {s_dat['peak_rf2_kn']:.6f})")
    print(f"  Wall speedup RIKS/MC: {r_wall/mc_wall:.2f}x solver wall ({(1 - mc_wall/r_wall)*100:.2f}% reduction); PBS 28646/791.3 = {28646.0/mc_wall:.2f}x")
    print(f"  CPU speedup RIKS/MC: {r_cpu/mc_cpu:.2f}x")

    # Find RIKS state around u2=0.005829 (where STATIC stopped) and u2=0.007047 (where MC stopped)
    pts_r = r_dat["points"]
    pts_s = s_dat["points"]
    pts_mc = mc["rf_curve_points"]
    # Closest RIKS point after peak to u2=0.007047
    post_pk_r = [p for p in pts_r if p[0] >= r_dat["peak_u2_mm"]]
    near_mc_end = min(post_pk_r, key=lambda p: abs(p[0] - 0.007047))
    # First RIKS point below 5% peak
    sev_r = next((p for p in post_pk_r if p[1] < 0.05 * r_pk), None)
    print(f"  RIKS at u2~0.007047: u2={near_mc_end[0]:.6f} mm, RF2={near_mc_end[1]:.6f} kN (vs MC 0.142298 kN)")
    print(f"  RIKS first <5% peak: u2={sev_r[0]:.6f} mm, RF2={sev_r[1]:.6f} kN")

    # Write clean Case 5 validation JSON
    c5_val = {
        "pbs_job_id": "1425705.mmaster02",
        "job_name": "PK_NORM_C5_RIKS",
        "run_dir": riks["run_dir"],
        "uel_sha256": riks["uel_sha256"],
        "pbs_terminal_state": {
            "job_state": "F",
            "exit_status": 0,
            "pbs_walltime": "07:57:26",
            "pbs_walltime_s": 28646,
            "pbs_cput": "07:53:59",
            "pbs_cput_s": 28439,
            "exec_host": "mnode014/2",
            "queue": "mediumq",
        },
        "discretization": riks["inp"],
        "solver_summary": {
            "abaqus_completion": "THE ANALYSIS HAS COMPLETED SUCCESSFULLY",
            "termination_reason": "LPF exceeded 1.0 (LPF=1.010 at Step 2 Inc 408)",
            "solver_wall_time_s": r_wall,
            "solver_cpu_time_s": r_cpu,
            "peak_memory_mb": riks["msg"]["peak_memory_mb"],
            "converged_increments": riks["sta"]["converged_incs"],
            "step1_converged_increments": riks["sta"]["step_conv"]["1"],
            "step2_converged_increments": riks["sta"]["step_conv"]["2"],
            "cutbacks": riks["sta"]["cutbacks"],
            "total_attempts": riks["sta"]["attempts"],
            "sta_total_iterations": riks["sta"]["sta_total_iters"],
            "msg_analysis_summary_iterations": 1827,
            "riks_negative_dlpf_increments": riks["sta"]["riks_neg_dlpf_count"],
            "u2_snapback_reversals": r_dat["u2_reversals_snapback_count"],
            "analysis_warnings": 0,
            "errors": 0,
        },
        "mechanical_response": {
            "peak_rf2_kn": r_pk,
            "peak_u2_mm": r_dat["peak_u2_mm"],
            "terminal_rf2_kn": r_term,
            "terminal_u2_mm": r_dat["terminal_u2_mm"],
            "terminal_rf2_pct_of_peak": round(r_pct, 4),
            "load_drop_pct": round(100.0 - r_pct, 4),
            "reached_severance_below_5pct_peak": r_pct < 5.0,
            "first_below_5pct_peak_u2_mm": round(sev_r[0], 6),
            "first_below_5pct_peak_rf2_kn": round(sev_r[1], 6),
        },
        "comparisons": {
            "vs_method_c_1425158": {
                "method_c_peak_rf2_kn": mc_pk,
                "peak_rf2_diff_pct": round((r_pk - mc_pk) / mc_pk * 100.0, 4),
                "method_c_terminal_u2_mm": 0.0070471525,
                "method_c_terminal_rf2_kn": mc_term,
                "method_c_elements_peak": 15708,
                "element_reduction_pct": round((1.0 - 15708.0 / 155054.0) * 100.0, 2),
                "method_c_solver_wall_s": mc_wall,
                "wall_time_ratio_to_terminal": round(r_wall / mc_wall, 2),
                "endpoint_caveat": "1425705 RIKS solved to full severance (u2=0.010156 mm, RF2=0.000838 kN, 99.89% drop) whereas Method C 1425158 solved 5 cycles to u2=0.007047 mm, RF2=0.142298 kN (80.92% drop).",
            },
            "vs_static_normal_1425228": {
                "static_peak_rf2_kn": s_dat["peak_rf2_kn"],
                "static_terminal_u2_mm": s_dat["terminal_u2_mm"],
                "static_terminal_rf2_kn": s_dat["terminal_rf2_kn"],
                "static_solver_wall_s": stat["msg"]["wall_time_s"],
                "static_stop_reason": "dt_min=1.0E-8 exhausted at brittle snap-through (18.36% drop)",
                "peak_rf2_diff_pct": round((r_pk - s_dat["peak_rf2_kn"]) / s_dat["peak_rf2_kn"] * 100.0, 4),
            },
        },
        "case2_riks_1425704_status": "STILL_RUNNING_UNTOUCHED",
    }
    out_val = ROOT / "results/validation/normal_baseline_resolution/case5_normal_riks_validation.json"
    out_val.write_text(json.dumps(c5_val, indent=2), encoding="utf-8")

    # Plot Case 5 RIKS vs STATIC vs Method C
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.8), dpi=180, facecolor="white")
    fig.suptitle(
        "Case 5 (Seven-Hole Plate): Area-Refined *STATIC, RIKS Normal (1425705) vs *STATIC (1425228) & Method C (1425158)",
        fontsize=12.8, weight="bold", color="#14283c", y=0.97
    )

    arr_r = np.array([[0.0, 0.0]] + pts_r)
    arr_s = np.array([[0.0, 0.0]] + pts_s)
    arr_mc = np.array(pts_mc)

    ax1.plot(arr_r[:, 0], arr_r[:, 1], color="#1b4f72", lw=2.0, label="Normal *STATIC, RIKS 1425705 (155,054 el, 28,601 s)")
    ax1.plot(arr_s[:, 0], arr_s[:, 1], color="#7f8c8d", lw=2.2, ls=":", label="Normal *STATIC 1425228 (aborted $dt_{\\min}$, $u_2=0.00583$)")
    ax1.plot(arr_mc[:, 0], arr_mc[:, 1], color="#c0392b", lw=2.1, ls="--", label="Method C Adaptive 1425158 (15,708 peak el, 791.3 s)")
    ax1.scatter([r_dat["peak_u2_mm"]], [r_pk], color="#1b4f72", s=38, zorder=6)
    ax1.scatter([r_dat["terminal_u2_mm"]], [r_term], color="#1b4f72", marker="D", s=42, zorder=6)
    ax1.set_xlim(0.0, 0.0108)
    ax1.set_ylim(-0.03, 0.98)
    ax1.set_xlabel("Displacement $u_2$ (mm)", weight="bold")
    ax1.set_ylabel("Reaction Force $\\mathrm{RF}_2$ (kN)", weight="bold")
    ax1.set_title("(a) Load-Displacement Curve (Snap-Back Traversed by RIKS)", weight="bold")
    ax1.grid(True)
    ax1.legend(loc="upper right", fontsize=8.3, framealpha=0.94)

    # Panel (b): Mesh & Walltime comparison bar chart
    labels = ["Normal *STATIC\n1425228 (partial)", "Normal RIKS\n1425705 (severed)", "Method C\n1425158 (5 cyc)"]
    walls = [5011.0 / 60.0, 28601.0 / 60.0, 791.3 / 60.0]
    elems_k = [155.054, 155.054, 15.708]
    x = np.arange(len(labels))
    w = 0.36
    b1 = ax2.bar(x - w / 2, walls, width=w, color=["#95a5a6", "#1b4f72", "#c0392b"], label="Solver Wall Time (min)")
    ax2_r = ax2.twinx()
    b2 = ax2_r.bar(x + w / 2, elems_k, width=w, color=["#d5dbdb", "#5dade2", "#f1948a"], edgecolor="#34495e", lw=0.7, label="Peak Physical Elements ($\\times 10^3$)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=9.5, weight="bold")
    ax2.set_ylabel("Solver Wall Time (minutes)", weight="bold", color="#1b4f72")
    ax2_r.set_ylabel("Peak Physical Elements ($\\times 10^3$)", weight="bold", color="#7b241c")
    ax2.set_ylim(0, 560)
    ax2_r.set_ylim(0, 185)
    ax2.set_title("(b) Computational Cost & Mesh Size (1 CPU, 8 GB)", weight="bold")
    ax2.grid(True, axis="y")
    h1, l1 = ax2.get_legend_handles_labels()
    h2, l2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, l1 + l2, loc="upper right", fontsize=8.4, framealpha=0.92)
    for bar, val in zip(b1, walls):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 10, f"{val:.1f}m", ha="center", va="bottom", fontsize=8.8, weight="bold")
    for bar, val in zip(b2, elems_k):
        ax2_r.text(bar.get_x() + bar.get_width() / 2, val + 3, f"{val:.1f}k", ha="center", va="bottom", fontsize=8.8, weight="bold")

    fig.tight_layout(rect=[0, 0, 1, 0.92])
    out_fig5 = ROOT / "results/figures/fig_case5_riks_vs_method_c.png"
    fig.savefig(out_fig5, dpi=180)
    plt.close(fig)
    print("Wrote Case 5 figure:", out_fig5)
    return c5_val


if __name__ == "__main__":
    inspect_and_write_case3()
    inspect_and_write_case5()
