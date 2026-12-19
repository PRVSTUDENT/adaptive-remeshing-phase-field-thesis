#!/usr/bin/env python3
"""Build verified cross-case Method C severance summary table (Cases 1-4)
from canonical cycle metrics JSONs, cost accounting JSONs, and qstat_summary.json.

Outputs:
  - METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.json
  - METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.csv
  - METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.md
"""
from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
QSTAT_PATH = ROOT / "scratchpad/c2_nols_ev/case3_overlay_refs/qstat_summary.json"

OUT_JSON = HERE / "METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.json"
OUT_CSV = HERE / "METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.csv"
OUT_MD = HERE / "METHOD_C_CROSS_CASE_SEVERANCE_TABLE_20261219.md"


def sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def parse_hms(s: str | None) -> float:
    if not s:
        return 0.0
    parts = s.split(":")
    if len(parts) == 3:
        h, m, sec = parts
        return int(h) * 3600.0 + int(m) * 60.0 + float(sec)
    if len(parts) == 2:
        m, sec = parts
        return int(m) * 60.0 + float(sec)
    return float(s)


def sum_qstat(qstat: dict, ids: list[str]) -> tuple[float, list[str]]:
    tot = 0.0
    missing = []
    for j in ids:
        rec = qstat.get(j)
        if not rec or rec.get("missing") or not rec.get("walltime"):
            missing.append(j)
        else:
            tot += parse_hms(rec["walltime"])
    return tot, missing


def main() -> int:
    qstat = json.loads(QSTAT_PATH.read_text(encoding="utf-8"))
    c1 = json.loads((HERE / "C1_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))
    c2 = json.loads((HERE / "C2_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))
    c3 = json.loads((HERE / "C3_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))
    c3_cost = json.loads((HERE / "C3_R125_NOLS_COST_ACCOUNTING.json").read_text(encoding="utf-8"))
    c4 = json.loads((HERE / "C4_R125_NOLS_CYCLE_METRICS.json").read_text(encoding="utf-8"))
    c4_cost = json.loads((HERE / "C4_R125_NOLS_COST_ACCOUNTING.json").read_text(encoding="utf-8"))
    c3_ovl = json.loads((HERE / "C3_THREEWAY_OVERLAY_AUDIT_20261219.json").read_text(encoding="utf-8"))

    # Case 1 exact cost from qstat_summary.json (donor 1429623 + C01-C08 DC+SOLVE; donor DC ID not recorded in summary JSON)
    c1_dc_ids = [c["dc_pbs_job_id"] for c in c1["cycles"]]
    c1_sv_ids = [c["pbs_job_id"] for c in c1["cycles"]]
    c1_donor_id = [c1["donor_base_job"]]
    c1_dc_s, c1_dc_miss = sum_qstat(qstat, c1_dc_ids)
    c1_sv_s, c1_sv_miss = sum_qstat(qstat, c1_sv_ids)
    c1_don_s, c1_don_miss = sum_qstat(qstat, c1_donor_id)
    c1_total_s = c1_dc_s + c1_sv_s + c1_don_s
    c1_holds = [c["rf2_hold_end_jump_pct"] for c in c1["cycles"]]
    c1_heal_d = sum(c["d_healing_count"] for c in c1["cycles"])
    c1_heal_h = sum(c["h_healing_count"] for c in c1["cycles"])
    c1_final = c1["cycles"][-1]

    # Case 2 exact cost from qstat_summary.json (donor 1429595 + accepted C01-C04,C05C,C06,C07,C08 + rejected C05 1429908 & C05B 1429910)
    c2_dc_ids = [c["dc_pbs_job_id"] for c in c2["cycles"]]
    c2_sv_ids = [c["pbs_job_id"] for c in c2["cycles"]]
    c2_rej_dc_ids = ["1429907.mmaster02", "1429909.mmaster02"]
    c2_rej_sv_ids = ["1429908.mmaster02", "1429910.mmaster02"]
    c2_donor_id = [c2["baseline_c00"]["pbs_job_id"]]
    c2_dc_s, c2_dc_miss = sum_qstat(qstat, c2_dc_ids)
    c2_sv_s, c2_sv_miss = sum_qstat(qstat, c2_sv_ids)
    c2_rdc_s, c2_rdc_miss = sum_qstat(qstat, c2_rej_dc_ids)
    c2_rsv_s, c2_rsv_miss = sum_qstat(qstat, c2_rej_sv_ids)
    c2_don_s, c2_don_miss = sum_qstat(qstat, c2_donor_id)
    c2_acc_solve_s = c2_sv_s + c2_don_s
    c2_total_s = c2_dc_s + c2_sv_s + c2_rdc_s + c2_rsv_s + c2_don_s
    c2_holds = [c["rf2_hold_end_jump_pct"] for c in c2["cycles"]]
    c2_peak = max(c["rf2_end_kN"] for c in c2["cycles"])
    c2_peak_lbl = max(c2["cycles"], key=lambda c: c["rf2_end_kN"])["label"]
    c2_heal_d = sum(c["d_healing_count"] for c in c2["cycles"])
    c2_heal_h = sum(c["h_healing_count"] for c in c2["cycles"])
    c2_final = c2["cycles"][-1]

    # Case 3 exact numbers (from C3 metrics, cost accounting, and overlay full-history audit)
    c3_holds = [c["rf2_hold_end_jump_pct"] for c in c3["accepted_cycles"]]
    c3_heal_d = sum(c["d_healing_count"] for c in c3["accepted_cycles"])
    c3_heal_h = sum(c["h_healing_count"] for c in c3["accepted_cycles"])
    c3_final = c3["accepted_cycles"][-1]
    c3_peak_kN = c3_ovl["curves"]["method_c_r2_causal_c00_c07d"]["peak_rf2_kN"]
    c3_peak_u2 = c3_ovl["curves"]["method_c_r2_causal_c00_c07d"]["peak_u2_mm"]
    c3_bench_partial_peak = c3["benchmark_peak_kN"]

    # Case 4 exact numbers (check full history CSV for exact intra-cycle peak too)
    c4_hist = list(csv.DictReader((HERE / "C4_R125_NOLS_FULL_HISTORY.csv").open("r", encoding="utf-8")))
    c4_peak_row = max(c4_hist, key=lambda r: float(r["rf2_kN"]))
    c4_holds = [c["rf2_hold_end_jump_pct"] for c in c4["accepted_cycles"]]
    c4_heal_d = sum(c["d_healing_count"] for c in c4["accepted_cycles"])
    c4_heal_h = sum(c["h_healing_count"] for c in c4["accepted_cycles"])
    c4_final = c4["accepted_cycles"][-1]
    c4_acc_peak_kN = c4["peak_accepted_rf2_kN"]

    rows = [
        {
            "case": "Case 1",
            "geometry_and_l0": "1x1 mm edge notch, 0 holes, l0=0.0075 mm",
            "donor_job_and_cutoff": f"{c1['donor_base_job']} S{c1['donor_cutoff']['step']} Inc{c1['donor_cutoff']['inc']} (u2={c1['donor_cutoff']['u2_mm']:.6f}, {c1['donor_cutoff']['elems']} el)",
            "accepted_cycles": f"8 (C01-C08)",
            "rejected_or_failed_attempts": 0,
            "final_elems_q4_t3": f"{c1_final['elems']} ({c1_final['q4']} Q4 + {c1_final['t3']} T3; 0 ties)",
            "peak_rf2_kN": round(c1["peak_rf2_observed_cycle_kN"], 6),
            "peak_source_note": "C05 terminal (1.032959 kN; Normal R3 1430160 peak 0.793233 kN -> +30.22% vs Normal)",
            "terminal_rf2_kN": round(c1["terminal_rf2_kN"], 6),
            "terminal_u2_mm": c1_final["u2_end_mm"],
            "terminal_pct_of_peak": f"{c1['terminal_pct_of_c05_peak']:.2f}% (own C05 peak)",
            "hold_rf2_jump_range_pct": f"{min(c1_holds):.2f}% to {max(c1_holds):.2f}%",
            "healing_d_h": f"{c1_heal_d}/{c1_heal_h}",
            "holes_untouched": "N/A (0 holes)",
            "spine_solve_wall_min": round((c1_sv_s + c1_don_s) / 60.0, 2),
            "grand_total_pbs_wall_min": round(c1_total_s / 60.0, 2),
            "cost_note": f"Donor SOLVE+C01-C08 DC+SOLVE from qstat ({c1_total_s:.0f} s); excludes donor DC & offline remesh/checks",
            "gate_status": "ALL 8 PASS (SEVERED)",
            "key_caveats": "Method C peak +30.22% vs complete Normal R3 (1430160); donor DC walltime not in JSON; offline remesh overhead excluded.",
        },
        {
            "case": "Case 2",
            "geometry_and_l0": "1x1 mm notch + 1 off-center hole, l0=0.0075 mm",
            "donor_job_and_cutoff": f"{c2['baseline_c00']['pbs_job_id']} S1 Inc190 (u2={c2['baseline_c00']['u2_mm']:.6f}, {c2['baseline_c00']['elems']} el)",
            "accepted_cycles": "8 (C01-C04, C05C, C06*, C07, C08)",
            "rejected_or_failed_attempts": 2,
            "final_elems_q4_t3": f"{c2_final['elems']} ({c2_final['q4']} Q4 + {c2_final['t3']} T3; 0 ties)",
            "peak_rf2_kN": round(c2_peak, 6),
            "peak_source_note": f"{c2_peak_lbl} terminal (0.639831 kN; Normal 36h 1430228 still running)",
            "terminal_rf2_kN": round(c2_final["rf2_end_kN"], 6),
            "terminal_u2_mm": c2_final["u2_end_mm"],
            "terminal_pct_of_peak": f"{100.0 * c2_final['rf2_end_kN'] / c2_peak:.2f}% (own C03 peak; 4.74% of C07)",
            "hold_rf2_jump_range_pct": f"{min(c2_holds):.2f}% to {max(c2_holds):.2f}% (excl. C06: -1.86% to -0.05%)",
            "healing_d_h": f"{c2_heal_d}/{c2_heal_h}",
            "holes_untouched": "1/1 hole untouched",
            "spine_solve_wall_min": round(c2_acc_solve_s / 60.0, 2),
            "grand_total_pbs_wall_min": round(c2_total_s / 60.0, 2),
            "cost_note": f"Donor SOLVE+C01-C08 DC+SOLVE+rejected C05/C05B ({c2_total_s:.0f} s); excludes donor DC & offline remesh/checks",
            "gate_status": "SEVERED w/ C06 BREACH*",
            "key_caveats": "*Pre-protocol C06 (1429954) jumped -12.14% (>5% gate) w/ 1 frame min_dd=-2.98e-8 (<1e-7 tol); motivating event for rollback protocol. C05/C05B (1429908/10) Exit 1 preserved. Post-breach severance NOT gate-qualified. Normal 36h 1430228 pending.",
        },
        {
            "case": "Case 3",
            "geometry_and_l0": "65x120 mm 3-hole notched plate w/ pins, l0=0.285 mm",
            "donor_job_and_cutoff": f"{c3['donor']['solve_pbs_job_id']} S{c3['donor']['causal_prefix_step']} Inc{c3['donor']['causal_prefix_inc']} (u2={c3['donor']['u2_mm']:.6f}, {c3['donor']['elems']} el)",
            "accepted_cycles": "7 spine (C00-C04, C06L, C07D) + off-spine C05",
            "rejected_or_failed_attempts": 7,
            "final_elems_q4_t3": f"{c3_final['elems']} ({c3_final['q4']} Q4 + {c3_final['t3']} T3; 0 ties)",
            "peak_rf2_kN": round(c3_peak_kN, 6),
            "peak_source_note": f"C06L S2 Inc42 @ u2={c3_peak_u2:.4f} mm (+26.86% vs 1429990/1430156 partial {c3_bench_partial_peak:.6f} kN; HND-030 cited rounded 5.363 kN / +26.7%)",
            "terminal_rf2_kN": round(c3_final["rf2_end_kN"], 6),
            "terminal_u2_mm": c3_final["u2_end_mm"],
            "terminal_pct_of_peak": f"{100.0 * c3_final['rf2_end_kN'] / c3_bench_partial_peak:.2f}% bench partial / {100.0 * c3_final['rf2_end_kN'] / c3_peak_kN:.2f}% own C06L",
            "hold_rf2_jump_range_pct": f"{min(c3_holds):.2f}% to {max(c3_holds):.2f}%",
            "healing_d_h": f"{c3_heal_d}/{c3_heal_h}",
            "holes_untouched": "3/3 holes untouched",
            "spine_solve_wall_min": c3_cost["totals"]["severance_spine_solve_wall_min"],
            "grand_total_pbs_wall_min": c3_cost["totals"]["grand_total_wall_min"],
            "cost_note": f"Full PBS DC+SOLVE incl. off-spine C05 & 7 rejected/failed attempts ({c3_cost['totals']['grand_total_wall_sec']:.0f} s); excludes offline remesh/checks",
            "gate_status": "ALL ACCEPTED PASS (SEVERED)",
            "key_caveats": "PEAK OVERSHOOT +26.86% (+26.7% rounded HND-030) vs partial benchmark 4.2319 kN — do NOT claim peak accuracy. C06A-E failed at C05 donor; forked from C04->C06L. C07-A1 (1430262) & C07C (1430275 AUTH64) preserved. Normal 36h 1430156 running & Method A 168h 1430273 queued. ~4.98 mm far-edge tail remaining.",
        },
        {
            "case": "Case 4",
            "geometry_and_l0": "1x1 mm 7-hole plate (no initial slit), l0=0.0080 mm",
            "donor_job_and_cutoff": f"{c4['donor_base']['job_id']} S{c4['donor_base']['step']} Inc{c4['donor_base']['inc']} (u2={c4['donor_base']['u2_mm']:.6f}, {c4['donor_base']['elems']} el)",
            "accepted_cycles": "6 (C01-C03, C04B, C05, C06)",
            "rejected_or_failed_attempts": 1,
            "final_elems_q4_t3": f"{c4_final['elems']} ({c4_final['q4']} Q4 + {c4_final['t3']} T3; 0 ties)",
            "peak_rf2_kN": round(float(c4_peak_row["rf2_kN"]), 6),
            "peak_source_note": f"FULL_HISTORY row {c4_peak_row['label']} S{c4_peak_row['step']} Inc{c4_peak_row['inc']} @ u2={float(c4_peak_row['u2_mm']):.6f} mm (C01 terminal {c4_acc_peak_kN:.6f} kN)",
            "terminal_rf2_kN": round(c4_final["rf2_end_kN"], 6),
            "terminal_u2_mm": c4_final["u2_end_mm"],
            "terminal_pct_of_peak": f"{c4['latest_pct_of_peak']:.2f}% (own C01 peak)",
            "hold_rf2_jump_range_pct": f"{min(c4_holds):.2f}% to {max(c4_holds):.2f}%",
            "healing_d_h": f"{c4_heal_d}/{c4_heal_h}",
            "holes_untouched": "7/7 holes untouched",
            "spine_solve_wall_min": round(c4_cost["totals"]["accepted_solve_wall_sec"] / 60.0, 2),
            "grand_total_pbs_wall_min": c4_cost["totals"]["grand_total_wall_min"],
            "cost_note": f"Donor DC+SOLVE + C01-C06 + rejected C04-A1 ({c4_cost['totals']['grand_total_wall_sec']:.0f} s); excludes offline remesh/checks",
            "gate_status": "ALL 6 PASS (SEVERED)",
            "key_caveats": "V7C donor terminal had non-blocking G2 (5.958e-6) & G6 ramp (3.784e-5) notes (prefix Inc733 strictly pre-peak). C04-A1 (1430016) Exit 1 preserved & rolled back via C04B (1430152). Normal 36h 1430043 running.",
        },
    ]

    summary = {
        "schema": "METHOD_C_CROSS_CASE_SEVERANCE_TABLE_V1",
        "generated_by_model": "Gemini Helium (High)",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "hpc_submissions": 0,
        "uel_method_c_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
        "uel_frozen_baseline_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
        "missing_qstat_checks": {
            "case1": c1_dc_miss + c1_sv_miss + c1_don_miss,
            "case2": c2_dc_miss + c2_sv_miss + c2_rdc_miss + c2_rsv_miss + c2_don_miss,
        },
        "cases": rows,
        "source_hashes": {
            "C1_R125_NOLS_CYCLE_METRICS.json": sha256_upper(HERE / "C1_R125_NOLS_CYCLE_METRICS.json"),
            "C2_R125_NOLS_CYCLE_METRICS.json": sha256_upper(HERE / "C2_R125_NOLS_CYCLE_METRICS.json"),
            "C3_R125_NOLS_CYCLE_METRICS.json": sha256_upper(HERE / "C3_R125_NOLS_CYCLE_METRICS.json"),
            "C3_R125_NOLS_COST_ACCOUNTING.json": sha256_upper(HERE / "C3_R125_NOLS_COST_ACCOUNTING.json"),
            "C4_R125_NOLS_CYCLE_METRICS.json": sha256_upper(HERE / "C4_R125_NOLS_CYCLE_METRICS.json"),
            "C4_R125_NOLS_COST_ACCOUNTING.json": sha256_upper(HERE / "C4_R125_NOLS_COST_ACCOUNTING.json"),
            "C3_THREEWAY_OVERLAY_AUDIT_20261219.json": sha256_upper(HERE / "C3_THREEWAY_OVERLAY_AUDIT_20261219.json"),
        },
        "global_caveats": [
            "All four Method C cases reached <5% peak RF2 severance with 0 hanging ties and all geometric holes untouched; however, Case 2 carries pre-protocol C06 gate breach (-12.14% RF2 hold jump) and Case 3 carries +26.86% (+26.7% rounded HND-030) peak overshoot vs partial benchmark 4.231911 kN.",
            "All PBS walltimes exclude local Python/Gmsh remeshing, state-transfer, and offline re-equilibration check time; Cases 1 and 2 also exclude their unindexed donor DC job walltimes (~20-30 s each, not recorded in cycle metrics JSON).",
            "Normal baseline comparisons remain pending for Cases 2 (1430228), 3 (1430156), and 4 (1430043); Case 1 Normal R3 (1430160) is complete.",
        ],
    }

    OUT_JSON.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    cols = list(rows[0].keys())
    with OUT_CSV.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    md_lines = [
        "# Method C Cross-Case Severance Summary Table (Cases 1–4, 2026-12-19)",
        "",
        "- **Generated by model**: `Gemini Helium (High)`",
        "- **Branch**: `exp/method-c-adaptive-increment-controller-v1-r3`",
        "- **Method C UEL**: `f42_mixed_uel_committed_obstacle_exp_v5_r2.for` (`3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35`); frozen baseline (`CE8D5EDC...`) untouched.",
        "- **New HPC jobs**: `0`",
        "- **Master goal**: `METHOD_C_NORMAL_BASELINE_RESOLUTION_V1` (**OPEN**)",
        "",
        "## Summary Matrix",
        "",
        "| Case | Geometry & $l_0$ | Donor & Causal Cutoff | Accepted Cycles | Rejected / Failed | Final Mesh (Q4+T3, ties) | Peak $RF_2$ (kN) | Terminal $RF_2$ (kN) @ $u_2$ (mm) | Terminal / Peak | Hold $RF_2$ Jump Range | Healing (d/H) | Holes | Spine SOLVE (min) | Grand Total PBS (min) | Gate Status |",
        "|---|---|---|---:|---:|---|---:|---|---:|---|---:|---|---:|---:|---|",
    ]
    for r in rows:
        md_lines.append(
            f"| **{r['case']}** | {r['geometry_and_l0']} | {r['donor_job_and_cutoff']} | {r['accepted_cycles']} | "
            f"{r['rejected_or_failed_attempts']} | {r['final_elems_q4_t3']} | `{r['peak_rf2_kN']:.6f}` | "
            f"`{r['terminal_rf2_kN']:.6f}` @ `{r['terminal_u2_mm']}` | {r['terminal_pct_of_peak']} | "
            f"{r['hold_rf2_jump_range_pct']} | {r['healing_d_h']} | {r['holes_untouched']} | "
            f"`{r['spine_solve_wall_min']:.2f}` | `{r['grand_total_pbs_wall_min']:.2f}` | {r['gate_status']} |"
        )
    md_lines += [
        "",
        "## Peak Notes, Cost Scope & Scientific Caveats",
        "",
    ]
    for r in rows:
        md_lines.append(f"### {r['case']}")
        md_lines.append(f"- **Peak basis**: {r['peak_source_note']}")
        md_lines.append(f"- **Cost scope**: {r['cost_note']}")
        md_lines.append(f"- **Caveats**: {r['key_caveats']}")
        md_lines.append("")
    md_lines += [
        "## Global Caveats",
        "",
    ]
    for g in summary["global_caveats"]:
        md_lines.append(f"- {g}")
    md_lines.append("")
    OUT_MD.write_text("\n".join(md_lines), encoding="utf-8")

    print(f"WROTE {OUT_JSON.name}, {OUT_CSV.name}, {OUT_MD.name}")
    for r in rows:
        print(f"  {r['case']}: peak={r['peak_rf2_kN']:.6f} kN | end={r['terminal_rf2_kN']:.6f} kN | spine={r['spine_solve_wall_min']:.2f} min | grand={r['grand_total_pbs_wall_min']:.2f} min | rej={r['rejected_or_failed_attempts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
