#!/usr/bin/env python3
"""Finalize one CASE2_PATHAHEAD_RERUN_V1 cycle: measure + gate audit + figures."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
V1 = ROOT / "results/validation/adaptive_increment_controller_v1"
V1_REL = "results/validation/adaptive_increment_controller_v1"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cycle", type=int, required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--inp", required=True)
    ap.add_argument("--pbs", required=True)
    ap.add_argument("--dc-pbs", required=True)
    ap.add_argument("--prev-metrics", default="")
    ap.add_argument("--donor-analysis", default="")
    a = ap.parse_args()
    if int(a.cycle) == 1:
        da = json.loads((ROOT / (a.donor_analysis or f"{V1_REL}/C2_PA_D0_DONOR_ANALYSIS.json")).read_text(encoding="utf-8"))
        pm = da["donor_prefix_meta"]
        du2, drf2, dee, defr, dmd = float(pm["u2_mm"]), float(pm["discrete_rf2_top_kN"]), float(pm["donor_e_elastic_kNmm"]), float(pm["donor_e_fracture_kNmm"]), float(pm["donor_max_d"])
    else:
        prev = json.loads((ROOT / (a.prev_metrics or f"{V1_REL}/C2_PA_C{int(a.cycle)-1:02d}_CYCLE_METRICS.json")).read_text(encoding="utf-8"))
        cf = prev["path_ahead_gate_audit"]["cutoff_frame"]
        ce = prev["path_ahead_gate_audit"]["cutoff_energies"]
        du2, drf2, dee, defr, dmd = float(cf["u2_mm"]), float(cf["rf2_kN"]), float(ce["e_elastic_kNmm"]), float(ce["e_fracture_kNmm"]), float(cf["max_d_nodal"])
    out_m = f"{V1_REL}/C2_PA_C{int(a.cycle):02d}_CYCLE_METRICS.json"
    out_csv = f"{V1_REL}/C2_PA_C{int(a.cycle):02d}_FRAME_GATE_AUDIT.csv"
    state = f"{V1_REL}/C2_PA_V1_CAMPAIGN_STATE.json"
    cmd = [sys.executable, str(V1 / "measure_c2_pa_cycle.py"), "--mode", "cycle",
           "--cycle", str(a.cycle), "--ev-dir", a.ev_dir, "--inp", a.inp, "--label", a.label,
           "--pbs", a.pbs, "--dc-pbs", a.dc_pbs,
           "--donor-u2", repr(du2), "--donor-rf2", repr(drf2), "--donor-e-el", repr(dee),
           "--donor-e-fr", repr(defr), "--donor-max-d", repr(dmd),
           "--out-json", out_m, "--out-frames-csv", out_csv, "--campaign-state", state]
    r = subprocess.run(cmd, capture_output=True, text=True, cwd=str(ROOT), timeout=600)
    if r.returncode != 0:
        print("MEASURE_FAILED", r.stdout[-2000:], r.stderr[-1200:])
        return 1
    print(r.stdout[-3000:])
    m = json.loads((ROOT / out_m).read_text(encoding="utf-8"))
    fig_prefix = f"{V1_REL}/figures/fig_c2_pa_c{int(a.cycle):02d}"
    cmd2 = [sys.executable, str(V1 / "plot_c2_pa_cycle.py"), "--ev-dir", a.ev_dir, "--inp", a.inp,
            "--label", f"{a.label} ({m['mesh']['elems']} el)", "--metrics-json", out_m, "--out-prefix", fig_prefix]
    r2 = subprocess.run(cmd2, capture_output=True, text=True, cwd=str(ROOT), timeout=300)
    if r2.returncode != 0:
        print("PLOT_FAILED", r2.stdout[-1500:], r2.stderr[-1200:])
        return 1
    print(r2.stdout[-800:])
    st = json.loads((ROOT / state).read_text(encoding="utf-8"))
    summary = {
        "cycle": int(a.cycle), "label": a.label, "metrics": out_m, "figure_prefix": fig_prefix,
        "elems": m["mesh"]["elems"], "u2_start_mm": m["u2_start_mm"], "u2_end_mm": m["u2_end_mm"],
        "hold_rf2_pct": m["hold"]["rf2_hold_end_jump_pct"], "hold_e_el_pct": m["hold"]["e_el_hold_end_jump_pct"],
        "hold_e_fr_pct": m["hold"]["e_fr_hold_end_jump_pct"], "heal": [m["hold"]["healing_d_count"], m["hold"]["healing_h_count"]],
        "rollback_breach": m["hold"]["rollback_gate_breach"],
        "max_d": [float(dmd), m["hold"]["end"]["max_d_nodal"], m["advance"]["max_d_end"]],
        "cutoff": m["path_ahead_gate_audit"]["cutoff_frame"],
        "cutoff_reason": m["path_ahead_gate_audit"]["cutoff_reason"],
        "first_trigger": m["path_ahead_gate_audit"]["first_trigger_frame"],
        "gate_frames_triggered": m["path_ahead_gate_audit"]["hold_trigger_frame_count"] + m["path_ahead_gate_audit"]["advance_trigger_frame_count"],
        "accepted_never_exits": m["path_ahead_gate_audit"]["causal_refined_zone_never_exited"] if "causal_refined_zone_never_exited" in m["path_ahead_gate_audit"] else m["path_ahead_gate_audit"]["refined_zone_always_inside_for_accepted_chain"],
        "accepted_max_h_l0": m["path_ahead_gate_audit"]["accepted_chain_max_h_over_l0_lookahead_intact"],
        "campaign_peak_kN": st.get("peak_rf2_kN"), "peak_vs_normal_partial_pct": st.get("peak_vs_normal_partial_pct"),
        "peak_vs_method_a_pct": st.get("peak_vs_method_a_pct"), "severed_5pct_peak": st.get("severed_5pct_of_peak"),
        "severed_5pct_method_a": st.get("severed_5pct_of_method_a"),
        "pbs": a.pbs, "dc_pbs": a.dc_pbs, "walltime": m.get("pbs_walltime"), "cput": m.get("pbs_cput"),
        "exit_status": m.get("exit_status"), "sta_ok": m.get("sta_completed_successfully"),
    }
    print("FINALIZE_SUMMARY:", json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
