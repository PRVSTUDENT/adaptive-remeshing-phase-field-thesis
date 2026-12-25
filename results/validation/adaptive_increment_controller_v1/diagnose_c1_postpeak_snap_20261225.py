#!/usr/bin/env python3
"""Case 1 V21DISC4L0 post-peak snap diagnosis (cycle 21-22) from committed evidence.

Produces a JSON + Markdown diagnosis with exact advance size, max_d trigger state,
tip-to-boundary distance, RF-u area/terminal and energy residual against the fixed
Normal Case 1 reference (1430160, peak 0.79323279 kN).
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
EV_ORIG = HERE / "autonomous_driver_v1_evidence/case1_real_v21disc4l0"
EV_TAIL = HERE / "autonomous_driver_v1_evidence/case1_real_v21disc4l0_tail"
NORMAL_CSV = Path(
    r"D:\Master thesis\normal-baselines-20261217\results\validation\normal_baseline_20261218"
    r"\rf_u_export_20261224\normal_case1_1430160_rf_u.csv"
)
OUT_JSON = HERE / "C1_V21DISC4L0_POSTPEAK_SNAP_DIAGNOSIS_20261225.json"
OUT_MD = HERE / "C1_V21DISC4L0_POSTPEAK_SNAP_DIAGNOSIS_20261225.md"


def trapz(pts):
    a = 0.0
    for (u0, f0), (u1, f1) in zip(pts, pts[1:]):
        a += 0.5 * (f0 + f1) * (u1 - u0)
    return a


def curve_at_x(pts, x):
    if x <= pts[0][0]:
        return pts[0][1]
    for (u0, f0), (u1, f1) in zip(pts, pts[1:]):
        if u0 <= x <= u1:
            if u1 == u0:
                return f1
            t = (x - u0) / (u1 - u0)
            return f0 + t * (f1 - f0)
    return pts[-1][1]


def area_up_to(pts, xmax):
    sub = [(u, f) for u, f in pts if u <= xmax]
    if sub and sub[-1][0] < xmax:
        sub.append((xmax, curve_at_x(pts, xmax)))
    return trapz(sub)


def main():
    tail = json.loads((EV_TAIL / "full_history.json").read_text(encoding="utf-8"))["rows"]
    orig = json.loads((EV_ORIG / "full_history.json").read_text(encoding="utf-8"))["rows"]
    by_id = {r["attempt_id"]: r for r in tail}
    acc = [r for r in tail if r["kind"] == "COARSE_DONOR" or (r["kind"] == "CYCLE_ATTEMPT" and r.get("accepted") is True)]

    normal_rows = list(csv.DictReader(NORMAL_CSV.open(encoding="utf-8")))
    npts = [(float(r["u2_mm"]), float(r["rf2_kn"])) for r in normal_rows]
    n_peak = max(npts, key=lambda p: p[1])
    n_term = npts[-1]

    def snap_row(aid):
        r = by_id[aid]
        tip_x = r.get("tip_x_mm")
        return {
            "attempt_id": aid,
            "cycle": r.get("cycle"),
            "status": r.get("status"),
            "advance_mm": r.get("advance_mm"),
            "u2_start_mm": r.get("u2_start_mm"),
            "u2_end_mm": r.get("u2_end_mm"),
            "max_d_before": r.get("max_d_before"),
            "max_d_after_hold": r.get("max_d_after_hold"),
            "max_d_end": r.get("max_d_end"),
            "rf2_end_kN": r.get("rf2_end_kN"),
            "rf2_pct_of_peak": r.get("rf2_pct_of_peak"),
            "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
            "rf2_transfer_inc1_jump_pct": r.get("rf2_transfer_inc1_jump_pct"),
            "e_el_end_kNmm": r.get("e_el_end_kNmm"),
            "e_fr_end_kNmm": r.get("e_fr_end_kNmm"),
            "tip_x_mm": tip_x,
            "tip_y_mm": r.get("tip_y_mm"),
            "tip_to_right_boundary_mm": (1.0 - float(tip_x)) if tip_x is not None else None,
            "late_stage_active": r.get("late_stage_active"),
            "elems": r.get("elems"),
            "nodes_d_ge_0p5": r.get("nodes_d_ge_0p5"),
            "snap_exception_applied": r.get("snap_exception_applied"),
            "snap_exception_reasons": r.get("snap_exception_reasons"),
            "severance_reached": r.get("severance_reached"),
            "path_ahead_guard_passed": r.get("path_ahead_guard_passed"),
            "path_ahead_mm": r.get("path_ahead_mm"),
        }

    # energy residual trajectory (W_ext linear ramp from origin to donor, then trapezoid on cycle endpoints)
    W = 0.0
    prev = (0.0, 0.0)
    residuals = []
    for r in acc:
        u = float(r["u2_end_mm"])
        f = float(r["rf2_end_kN"])
        W += 0.5 * (prev[1] + f) * (u - prev[0])
        el = float(r["e_el_end_kNmm"])
        fr = float(r["e_fr_end_kNmm"])
        prev = (u, f)
        residuals.append({
            "cycle": r.get("cycle"),
            "attempt_id": r.get("attempt_id"),
            "status": r.get("status"),
            "u2_end_mm": u,
            "rf2_end_kN": f,
            "W_ext_kNmm": W,
            "E_el_plus_E_fr_kNmm": el + fr,
            "energy_residual_kNmm": W - (el + fr),
            "energy_residual_pct_W": 100.0 * (W - (el + fr)) / W if W > 0 else None,
        })
    dpts = [(float(r["u2_end_mm"]), float(r["rf2_end_kN"])) for r in acc]
    d_peak = max(dpts, key=lambda p: p[1])
    d_last = dpts[-1]
    d_area_from_donor = trapz(dpts)
    d_area_from_origin_linear = trapz([(0.0, 0.0)] + dpts)
    n_area_full = trapz(npts)
    common_u = min(d_last[0], n_term[0])
    n_area_common = area_up_to(npts, common_u)
    d_area_common = area_up_to(dpts, common_u)

    diag = {
        "schema": "C1_V21DISC4L0_POSTPEAK_SNAP_DIAGNOSIS_V1",
        "date": "2026-12-25",
        "framework": "V21DISC4L0 disc donor R=4*l0 at notch/initial tip; no radius/geometry change",
        "evidence": {
            "original_run_history": str((EV_ORIG / "full_history.json").relative_to(ROOT)).replace("\\", "/"),
            "tail_run_history": str((EV_TAIL / "full_history.json").relative_to(ROOT)).replace("\\", "/"),
            "fixed_normal_case1_csv": str(NORMAL_CSV),
        },
        "fixed_reference_1430160": {
            "peak": {"u2_mm": n_peak[0], "rf2_kN": n_peak[1]},
            "terminal": {"u2_mm": n_term[0], "rf2_kN": n_term[1], "pct_peak": 100.0 * n_term[1] / n_peak[1]},
            "rf_u_area_full_kNmm": n_area_full,
            "rows": len(npts),
        },
        "old_disc_run_summary": {
            "peak": {"cycle": 12, "u2_mm": d_peak[0], "rf2_kN": d_peak[1],
                     "pct_of_fixed_peak": 100.0 * d_peak[1] / n_peak[1]},
            "terminal": {"cycle": 40, "u2_mm": d_last[0], "rf2_kN": d_last[1],
                         "pct_of_peak": 100.0 * d_last[1] / d_peak[1]},
            "rf_u_area_from_donor_u2_0p00495_kNmm": d_area_from_donor,
            "rf_u_area_from_origin_linear_ramp_kNmm": d_area_from_origin_linear,
            "rf_u_area_common_range_kNmm": {"u_max": common_u, "disc": d_area_common, "fixed": n_area_common},
            "area_ratio_disc_over_fixed_common": d_area_common / n_area_common,
        },
        "snap_cycles": {
            "cycle20_pre_snap": snap_row("cycle20_att01_h0"),
            "cycle21_snap_drop": snap_row("cycle21_att01_h0"),
            "cycle22_tail_restart": snap_row("cycle22_att01_h0_r1"),
        },
        "trigger_and_thresholds": {
            "causal_cutoff_rule": by_id["coarse_donor"].get("cutoff_rule"),
            "causal_cutoff_max_d": by_id["coarse_donor"].get("cutoff_max_d"),
            "causal_cutoff_trigger_value": by_id["coarse_donor"].get("cutoff_trigger_value"),
            "donor_cutoff_step": by_id["coarse_donor"].get("cutoff_step"),
            "donor_cutoff_inc": by_id["coarse_donor"].get("cutoff_inc"),
            "max_d_saturated_from_cycle": 13,
            "max_d_at_snap": 1.0,
            "hold_gate_pct": 5.0,
            "snap_exception_rf2_below_pct_peak": 40.0,
            "early_intervention_trigger_max_d": 0.20,
            "late_stage_trigger_rf2_below_pct_peak": 50.0,
        },
        "advance_sizes": {
            "cycle20_advance_mm": by_id["cycle20_att01_h0"].get("advance_mm"),
            "cycle21_advance_mm": by_id["cycle21_att01_h0"].get("advance_mm"),
            "cycle22_tail_advance_mm": by_id["cycle22_att01_h0_r1"].get("advance_mm"),
        },
        "tip_to_boundary_distance_mm": {
            "cycle19": 1.0 - float(by_id["cycle19_att01_h0"]["tip_x_mm"]),
            "cycle20": 1.0 - float(by_id["cycle20_att01_h0"]["tip_x_mm"]),
            "cycle21": 1.0 - float(by_id["cycle21_att01_h0"]["tip_x_mm"]),
            "cycle22": 1.0 - float(by_id["cycle22_att01_h0_r1"]["tip_x_mm"]),
            "boundary": "right plate edge x=1.0 mm; snap tip reaches x=1.0, y=0.5",
        },
        "energy_residual_trajectory": residuals,
        "energy_residual_key_cycles": {str(x["cycle"]): x for x in residuals if x["cycle"] in (1, 11, 12, 13, 19, 20, 21, 22, 40)},
        "diagnosis": (
            "The cycle21 snap is a physical drop from 28.95% to 0.514% of peak RF2 at fixed "
            "advance 3.75e-5 mm with max_d already saturated at 1.0 and the damage tip at the "
            "right boundary (x=1.0, 0.0 mm to boundary; it was 0.0941 mm away at cycle20). "
            "Step-1 hold continuity jumped -6.2115% (outside +/-5%), and the run only passed "
            "because snap_exception accepted it. The cycle22 tail restart (advance 1.0e-4 mm) "
            "then jumped +98.5124% on Step-2 inc1 transfer and -10.9983% hold, again snap-exception "
            "accepted. The energy residual jumps from ~-1.4% of external work at the peak to "
            "+19.6% after the snap, i.e., the snap breaks the energy balance. RF-u area over the "
            "common u2 range is only 23.6% of the fixed Normal Case 1 curve (76.4% below): the disc "
            "run loses essentially all load capacity at u2=0.00645 mm while the fixed curve still "
            "carries 0.37 kN at u2=0.0085 mm. Terminal RF2 is reached 0.00138 mm earlier in u2."
        ),
        "rerun_plan": {
            "contract_id": "AUTODRV_V1_CASE1_SINGLEJOB_EXACT_BINDING_V21DISC4L0_POSTPEAK",
            "config": "results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case1_v18.json",
            "checkpoint_resume_from_accepted_cycle": 11,
            "checkpoint_u2_mm": by_id["cycle11_att01_h0"].get("u2_end_mm"),
            "checkpoint_rf2_kN": by_id["cycle11_att01_h0"].get("rf2_end_kN"),
            "checkpoint_donor_max_d": by_id["cycle11_att01_h0"].get("max_d_end"),
            "early_intervention": {"enabled": True, "max_d_threshold": 0.20, "advance_scale": 0.5,
                                   "effective_advance_mm": 3.75e-05},
            "stricter_rollback": {"snap_exception_enabled": False, "policy": "half_advance",
                                   "halve_on_step1_hold_breach": True, "resume_from_accepted_cycle": 11},
            "gates_unchanged": {"hold_gate_pct": 5.0, "severance_rf2_fraction_of_peak": 0.05,
                                "max_halvings": 3, "healing_zero": True},
            "job_id": "1431513.mmaster02",
        },
    }
    OUT_JSON.write_text(json.dumps(diag, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    c20 = diag["snap_cycles"]["cycle20_pre_snap"]
    c21 = diag["snap_cycles"]["cycle21_snap_drop"]
    c22 = diag["snap_cycles"]["cycle22_tail_restart"]
    md = f"""# Case 1 V21DISC4L0 post-peak snap diagnosis (cycle 21-22)

Evidence: `{diag['evidence']['tail_run_history']}` plus fixed Normal Case 1 1430160 (`{NORMAL_CSV.name}`).

## Fixed reference (Normal Case 1, 1430160)
- Peak: RF2 = {n_peak[1]:.8f} kN at u2 = {n_peak[0]:.10f} mm
- Terminal: RF2 = {n_term[1]:.10f} kN ({100.0*n_term[1]/n_peak[1]:.4f}% peak) at u2 = {n_term[0]:.6f} mm
- RF-u area (full, 1001 states): {n_area_full:.6f} kN*mm

## Old V21DISC4L0 disc run (same donor, R=4*l0, no radius change)
- Peak: RF2 = {d_peak[1]:.8f} kN at u2 = {d_peak[0]:.6f} mm (cycle 12) = {100.0*d_peak[1]/n_peak[1]:.3f}% of fixed peak
- Terminal (cycle 40 tail): RF2 = {d_last[1]:.10f} kN ({100.0*d_last[1]/d_peak[1]:.3f}% peak) at u2 = {d_last[0]:.6f} mm
- RF-u area over common u2 range [0, {common_u:.5f}]: disc {d_area_common:.6f} vs fixed {n_area_common:.6f} kN*mm (ratio {d_area_common/n_area_common:.4f})
- RF-u area from origin (linear donor ramp): {d_area_from_origin_linear:.6f} kN*mm vs fixed {n_area_full:.6f} kN*mm

## Snap diagnosis (cycle 20 pre-snap, cycle 21 snap, cycle 22 tail restart)
| cycle | advance mm | u2 end mm | max_d | tip x mm | tip-to-right-boundary mm | RF2 end kN (% peak) | hold jump % | status |
|---|---|---|---|---|---|---|---|---|
| 20 | {c20['advance_mm']:.3g} | {c20['u2_end_mm']:.6f} | {c20['max_d_end']:.3f} | {c20['tip_x_mm']:.6f} | {c20['tip_to_right_boundary_mm']:.6f} | {c20['rf2_end_kN']:.8f} ({c20['rf2_pct_of_peak']:.3f}) | {c20['rf2_hold_end_jump_pct']:.4f} | {c20['status']} |
| 21 | {c21['advance_mm']:.3g} | {c21['u2_end_mm']:.6f} | {c21['max_d_end']:.3f} | {c21['tip_x_mm']:.6f} | {c21['tip_to_right_boundary_mm']:.6f} | {c21['rf2_end_kN']:.10f} ({c21['rf2_pct_of_peak']:.3f}) | {c21['rf2_hold_end_jump_pct']:.4f} | {c21['status']} |
| 22 | {c22['advance_mm']:.3g} | {c22['u2_end_mm']:.6f} | {c22['max_d_end']:.3f} | {c22['tip_x_mm']:.6f} | {c22['tip_to_right_boundary_mm']:.6f} | {c22['rf2_end_kN']:.10f} ({c22['rf2_pct_of_peak']:.3f}) | {c22['rf2_hold_end_jump_pct']:.4f} | {c22['status']} |

- Trigger max_d: causal-cutoff trigger threshold {diag['trigger_and_thresholds']['causal_cutoff_trigger_value']} (donor cutoff max_d {diag['trigger_and_thresholds']['causal_cutoff_max_d']:.6f}); max_d saturated at 1.0 from cycle 13 onward; early-intervention trigger 0.20 already exceeded at cycle 11 (donor max_d 0.6164).
- Cycle 21 Step-2 inc1 transfer jump {c21['rf2_transfer_inc1_jump_pct']:.4f}%; hold jump {c21['rf2_hold_end_jump_pct']:.4f}% vs ±5% gate; accepted only via snap_exception.
- Cycle 22 tail restart: transfer inc1 jump {c22['rf2_transfer_inc1_jump_pct']:.4f}%, hold jump {c22['rf2_hold_end_jump_pct']:.4f}%.

## Energy residual (W_ext from origin linear donor ramp minus (E_el + E_fr))
| cycle | u2 mm | RF2 kN | W_ext kN*mm | E_el+E_fr kN*mm | residual kN*mm | residual % W |
|---|---|---|---|---|---|---|
"""
    for cyc in (1, 11, 12, 13, 19, 20, 21, 22, 40):
        x = diag["energy_residual_key_cycles"][str(cyc)]
        md += f"| {cyc} | {x['u2_end_mm']:.6f} | {x['rf2_end_kN']:.8f} | {x['W_ext_kNmm']:.8f} | {x['E_el_plus_E_fr_kNmm']:.8f} | {x['energy_residual_kNmm']:.4e} | {x['energy_residual_pct_W']:.3f} |\n"
    md += f"""
## Diagnosis
{diag['diagnosis']}

## Rerun (job {diag['rerun_plan']['job_id']})
- Contract `{diag['rerun_plan']['contract_id']}`, config `{diag['rerun_plan']['config']}`
- Formal checkpoint-resume from accepted cycle 11 (u2 {diag['rerun_plan']['checkpoint_u2_mm']:.6f} mm, RF2 {diag['rerun_plan']['checkpoint_rf2_kN']:.6f} kN, donor max_d {diag['rerun_plan']['checkpoint_donor_max_d']:.6f}), before peak.
- Early intervention: trigger max_d >= 0.20 halves advance 7.5e-5 -> 3.75e-5 mm.
- Stricter rollback: snap_exception disabled; halve on hold breach (/2,/4,/8 max 3); no gate weakening (hold 5%, severance 5% peak, healing zero unchanged).
"""
    OUT_MD.write_text(md, encoding="utf-8")
    print(json.dumps({"json": str(OUT_JSON), "md": str(OUT_MD),
                      "area_ratio": d_area_common / n_area_common,
                      "terminal_residual_pct": diag["energy_residual_key_cycles"]["40"]["energy_residual_pct_W"]}, indent=2))


if __name__ == "__main__":
    main()
