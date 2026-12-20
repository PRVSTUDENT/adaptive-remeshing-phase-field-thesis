#!/usr/bin/env python3
"""Finalize one path-ahead lane cycle: measure -> gate audit -> figures -> campaign state."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
ENG = ROOT / "results/validation/pathahead_lanes/_engine"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lane", required=True, choices=["A1", "A2", "B1", "B2", "B3"])
    ap.add_argument("--case", default="")
    ap.add_argument("--cycle", type=int, required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--inp", required=True)
    ap.add_argument("--pbs", required=True)
    ap.add_argument("--dc-pbs", required=True)
    ap.add_argument("--prev-metrics", default="")
    ap.add_argument("--donor-analysis", default="")
    ap.add_argument("--zoom-half", type=float, default=0.05)
    a = ap.parse_args()
    lane_case = {"A1": "case1", "A2": "case4", "B1": "case1", "B2": "case2", "B3": "case4"}
    case = a.case or lane_case[a.lane]
    lane_dir = ROOT / "results/validation/pathahead_lanes" / a.lane
    lane_dir.mkdir(parents=True, exist_ok=True)
    out_m = lane_dir / f"{a.lane}_C{int(a.cycle):02d}_CYCLE_METRICS.json"
    out_csv = lane_dir / f"{a.lane}_C{int(a.cycle):02d}_FRAME_GATE_AUDIT.csv"
    state = lane_dir / f"{a.lane}_CAMPAIGN_STATE.json"
    if int(a.cycle) == 1:
        if not a.donor_analysis:
            raise SystemExit("--donor-analysis required for cycle 1")
        da = json.loads((ROOT / a.donor_analysis).read_text(encoding="utf-8"))
        pm = da["donor_prefix_meta"]
        du2 = float(pm["u2_mm"]); drf2 = float(pm["discrete_rf2_top_kN"])
        dee = float(pm["donor_e_elastic_kNmm"]); defr = float(pm["donor_e_fracture_kNmm"])
        dmd = float(pm["donor_max_d"])
    else:
        if not a.prev_metrics:
            raise SystemExit("--prev-metrics required for cycle > 1")
        prev = json.loads((ROOT / a.prev_metrics).read_text(encoding="utf-8"))
        cf = prev["path_ahead_gate_audit"]["cutoff_frame"]
        ce = prev["path_ahead_gate_audit"]["cutoff_energies"]
        du2, drf2, dee, defr, dmd = (float(cf["u2_mm"]), float(cf["rf2_kN"]),
                                      float(ce["e_elastic_kNmm"]), float(ce["e_fracture_kNmm"]),
                                      float(cf["max_d_nodal"]))
    cmd = [sys.executable, str(ENG / "pa_measure.py"), "--mode", "cycle",
           "--lane", a.lane, "--case", case, "--cycle", str(a.cycle), "--ev-dir", a.ev_dir,
           "--inp", a.inp, "--label", a.label, "--pbs", a.pbs, "--dc-pbs", a.dc_pbs,
           "--donor-u2", repr(du2), "--donor-rf2", repr(drf2), "--donor-e-el", repr(dee),
           "--donor-e-fr", repr(defr), "--donor-max-d", repr(dmd),
           "--out-json", str(out_m.relative_to(ROOT).as_posix()),
           "--out-frames-csv", str(out_csv.relative_to(ROOT).as_posix()),
           "--campaign-state", str(state.relative_to(ROOT).as_posix())]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=900)
    if r.returncode != 0:
        print("MEASURE_FAILED", r.stdout[-2000:], r.stderr[-1500:])
        return 1
    print(r.stdout[-2500:])
    m = json.loads(out_m.read_text(encoding="utf-8"))
    fig_prefix = lane_dir / "figures" / f"fig_{a.lane.lower()}_c{int(a.cycle):02d}"
    cmd2 = [sys.executable, str(ENG / "pa_plot.py"), "--lane", a.lane, "--case", case,
            "--ev-dir", a.ev_dir, "--inp", a.inp,
            "--label", f"{a.label} ({m['mesh']['elems']} el)",
            "--metrics-json", str(out_m.relative_to(ROOT).as_posix()),
            "--out-prefix", str(fig_prefix.relative_to(ROOT).as_posix()),
            "--zoom-half", str(a.zoom_half)]
    r2 = subprocess.run(cmd2, capture_output=True, text=True, cwd=str(ROOT), timeout=300)
    if r2.returncode != 0:
        print("PLOT_FAILED", r2.stdout[-1500:], r2.stderr[-1200:])
        return 1
    print(r2.stdout[-800:])
    st = json.loads(state.read_text(encoding="utf-8")) if state.is_file() else {}
    summary = {
        "lane": a.lane, "case": case, "cycle": int(a.cycle), "label": a.label,
        "metrics": str(out_m.relative_to(ROOT).as_posix()),
        "figure_prefix": str(fig_prefix.relative_to(ROOT).as_posix()),
        "elems": m["mesh"]["elems"], "u2_start_mm": m["u2_start_mm"], "u2_end_mm": m["u2_end_mm"],
        "hold_rf2_pct": m["hold"]["rf2_hold_end_jump_pct"],
        "hold_e_el_pct": m["hold"]["e_el_hold_end_jump_pct"],
        "hold_e_fr_pct": m["hold"]["e_fr_hold_end_jump_pct"],
        "heal": [m["hold"]["healing_d_count"], m["hold"]["healing_h_count"]],
        "rollback_breach": m["hold"]["rollback_gate_breach"],
        "max_d": [dmd, m["hold"]["end"]["max_d_nodal"], m["advance"]["max_d_end"]],
        "cutoff": m["path_ahead_gate_audit"]["cutoff_frame"],
        "cutoff_reason": m["path_ahead_gate_audit"]["cutoff_reason"],
        "first_trigger": m["path_ahead_gate_audit"]["first_trigger_frame"],
        "gate_frames_triggered": (m["path_ahead_gate_audit"]["hold_trigger_frame_count"] +
                                  m["path_ahead_gate_audit"]["advance_trigger_frame_count"]),
        "accepted_never_exits": m["path_ahead_gate_audit"]["refined_zone_always_inside_for_accepted_chain"],
        "accepted_max_h_l0": m["path_ahead_gate_audit"]["accepted_chain_max_h_over_l0_lookahead_intact"],
        "campaign_peak_kN": st.get("peak_rf2_kN"),
        "peak_vs_normal_partial_pct": st.get("peak_vs_normal_partial_pct"),
        "peak_vs_method_a_pct": st.get("peak_vs_method_a_pct"),
        "severed_5pct_peak": st.get("severed_5pct_of_peak"),
        "severed_5pct_method_a": st.get("severed_5pct_of_method_a"),
        "pbs": a.pbs, "dc_pbs": a.dc_pbs, "walltime": m.get("pbs_walltime"), "cput": m.get("pbs_cput"),
        "exit_status": m.get("exit_status"), "sta_ok": m.get("sta_completed_successfully"),
    }
    (lane_dir / f"{a.lane}_C{int(a.cycle):02d}_FINALIZE_SUMMARY.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print("FINALIZE_SUMMARY:", json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
