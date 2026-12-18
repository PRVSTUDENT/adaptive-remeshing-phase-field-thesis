#!/usr/bin/env python3
"""Measure Case 3 conforming-cycle metrics (l0=0.285 mm, 3/3 holes untouched) and rollback gate check."""
from __future__ import annotations

import argparse
import gzip
import json
import math
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\Adaptive remeshing")
THIS = ROOT / "results/validation/adaptive_increment_controller_v1"
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
for p in (str(ROOT), str(THIS), str(V2)):
    if p not in sys.path:
        sys.path.insert(0, p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import case3_common as c3  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ev-dir", required=True)
    ap.add_argument("--inp", required=True)
    ap.add_argument("--label", required=True)
    ap.add_argument("--cycle", type=int, required=True)
    ap.add_argument("--pbs", default="")
    ap.add_argument("--dc-pbs", default="")
    ap.add_argument("--donor-max-d", type=float, required=True)
    ap.add_argument("--donor-rf2", type=float, required=True)
    ap.add_argument("--donor-e-el", type=float, required=True)
    ap.add_argument("--donor-e-fr", type=float, required=True)
    ap.add_argument("--out-json", required=True)
    a = ap.parse_args()

    ev = Path(a.ev_dir)
    if not ev.is_absolute():
        ev = ROOT / ev
    inp = Path(a.inp)
    if not inp.is_absolute():
        inp = ROOT / inp
    mesh = c3.parse_c3_mesh(inp)
    nphys = len(mesh["quads"]) + len(mesh["tris"])
    circles = c3.detect_c3_circles(mesh["nodes"], mesh["quads"], mesh["tris"])
    hole_checks = []
    for c in circles:
        min_r = min(math.hypot(xy[0] - c["cx"], xy[1] - c["cy"]) for xy in mesh["nodes"].values())
        hole_checks.append({
            "cx": round(c["cx"], 6), "cy": round(c["cy"], 6), "r": round(c["r"], 6),
            "min_node_r": min_r, "untouched": bool(min_r >= c["r"] - 1.5e-5),
        })

    dat_incs = sixg.g0a.parse_dat_increments(next(ev.glob("*.dat")))
    odb = json.loads(gzip.decompress((ev / "odb_extract.json.gz").read_bytes()))
    m_model = aic.MeshModel(
        nodes=mesh["nodes"], quads=mesh["quads"], tris=mesh["tris"],
        n_top=set(mesh["n_top"]), n_bottom=set(mesh["n_bottom"]), n_pin=set(mesh["n_pin"]),
        elem_levels={e: 0 for e in list(mesh["quads"]) + list(mesh["tris"])},
        parent_map={}, hanging_ties=[], slit_y=c3.C3_SLIT_Y, slit_a0=c3.C3_SLIT_A0,
    )

    def _eval_frame(step_i: int, inc_i: int, fr_obj: dict) -> dict:
        rec = dat_incs[(step_i, inc_i)]
        u = {int(n): (float(v[0]), float(v[1])) for n, v in rec["phys"].items()}
        d = {int(n): max(0.0, min(1.0, float(rec["phys"][n][2]))) for n in sorted(mesh["nodes"])}
        mech = cand.compute_receiver_gp_mechanics_and_energies(
            receiver_mesh=itd2._mesh_to_transfer_dict(m_model),
            u_nodal=u, d_nodal=d, E_GPa=c3.C3_E, nu=c3.C3_NU, Gc=c3.C3_GC, l0=c3.C3_L0, k_res=c3.C3_KRES,
        )
        sdv1 = [float(r[2]) for r in fr_obj["sdvs"]["SDV1"]]
        return {
            "step": step_i, "inc": inc_i, "u2_mm": float(rec["rp"]["u2"]), "rf2_kN": float(rec["rp"]["rf2"]),
            "e_el_kNmm": float(mech["elastic_energy_degraded"]), "e_fr_kNmm": float(mech["fracture_energy_at2"]),
            "max_d_nodal": float(max(d.values())), "max_sdv1": float(max(sdv1)), "d_node": d,
        }

    steps = odb["steps"]
    frames1 = steps[0]["frames"]
    frames2 = steps[1]["frames"]
    s1_1 = _eval_frame(1, int(frames1[1]["increment"]), frames1[1])
    s1_end = _eval_frame(1, int(frames1[-1]["increment"]), frames1[-1])
    s2_end = _eval_frame(2, int(frames2[-1]["increment"]), frames2[-1])

    prev_d, prev_h = None, None
    min_dd, min_dh = 0.0, 0.0
    heal_d, heal_h = 0, 0
    n_frames = 0
    for st in steps:
        for fr in st["frames"]:
            if int(fr["increment"]) == 0:
                continue
            n_frames += 1
            cur_d = {(int(r[0]), int(r[1])): float(r[2]) for r in fr["sdvs"]["SDV1"]}
            cur_h = {(int(r[0]), int(r[1])): float(r[2]) for r in fr["sdvs"]["SDV2"]}
            if prev_d is not None and set(cur_d) == set(prev_d):
                dd = min(cur_d[k] - prev_d[k] for k in cur_d)
                dh = min(cur_h[k] - prev_h[k] for k in cur_h)
                min_dd = min(min_dd, dd)
                min_dh = min(min_dh, dh)
                if dd < -1.0e-8:
                    heal_d += 1
                if dh < -1.0e-12:
                    heal_h += 1
            prev_d, prev_h = cur_d, cur_h

    hi = [(d, n) for n, d in s2_end["d_node"].items() if d >= 0.5]
    n50 = len(hi)
    if hi:
        _, ntip = max(hi, key=lambda t: mesh["nodes"][t[1]][0])
        tip_xy = [mesh["nodes"][ntip][0], mesh["nodes"][ntip][1]]
        tip_source = "d>=0.5 node with max x"
    else:
        dmax_n = max(s2_end["d_node"], key=lambda n: s2_end["d_node"][n])
        tip_xy = [mesh["nodes"][dmax_n][0], mesh["nodes"][dmax_n][1]]
        tip_source = f"max-d node (d={s2_end['d_node'][dmax_n]:.4f} < 0.5)"

    rf2_hold_jump = (s1_end["rf2_kN"] / a.donor_rf2 - 1.0) * 100.0
    holes_all_ok = len(hole_checks) == 3 and all(h["untouched"] for h in hole_checks)
    gate = "PASS" if (abs(rf2_hold_jump) <= 5.0 and heal_d == 0 and heal_h == 0 and holes_all_ok) else "REJECTED_GATE_BREACH"
    sta_txt = next(ev.glob("*.sta")).read_text(encoding="utf-8", errors="replace")
    rf2_end = float(s2_end["rf2_kN"])
    rf2_pct_peak = 100.0 * rf2_end / c3.C3_BENCH_PEAK_KN
    severed = abs(rf2_end) < c3.C3_SEVERANCE_THRESHOLD_KN
    out = {
        "cycle": a.cycle, "label": a.label, "pbs_job_id": a.pbs, "dc_pbs_job_id": a.dc_pbs,
        "ev_dir": str(ev), "inp": str(inp), "l0_mm": c3.C3_L0, "gc_kn_mm": c3.C3_GC,
        "elems": nphys, "q4": len(mesh["quads"]), "t3": len(mesh["tris"]),
        "n_nodes": len(mesh["nodes"]), "hanging_ties": 0,
        "holes_detected": len(hole_checks), "all_3_holes_untouched": holes_all_ok,
        "hole_checks": hole_checks,
        "u2_start_mm": round(s1_1["u2_mm"], 7), "u2_end_mm": round(s2_end["u2_mm"], 7),
        "max_d_before": round(a.donor_max_d, 6), "max_d_after_hold": round(s1_end["max_d_nodal"], 6),
        "max_d_end": round(s2_end["max_d_nodal"], 6),
        "rf2_transfer_inc1_jump_pct": round((s1_1["rf2_kN"] / a.donor_rf2 - 1.0) * 100.0, 4),
        "rf2_hold_end_jump_pct": round(rf2_hold_jump, 4),
        "e_el_hold_end_jump_pct": round((s1_end["e_el_kNmm"] / a.donor_e_el - 1.0) * 100.0, 4),
        "e_fr_hold_end_jump_pct": round((s1_end["e_fr_kNmm"] / a.donor_e_fr - 1.0) * 100.0, 4),
        "rf2_end_kN": rf2_end, "e_el_end_kNmm": s2_end["e_el_kNmm"], "e_fr_end_kNmm": s2_end["e_fr_kNmm"],
        "rf2_pct_benchmark_peak": round(rf2_pct_peak, 4),
        "severance_threshold_kN": c3.C3_SEVERANCE_THRESHOLD_KN,
        "severed_below_5pct_peak": bool(severed),
        "d_healing_count": heal_d, "h_healing_count": heal_h, "min_dd": min_dd, "min_dh": min_dh,
        "n_frames_post_hold": n_frames, "tip_xy_mm": tip_xy, "tip_source": tip_source,
        "nodes_d_ge_0p5": n50,
        "sta_completed_successfully": "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in sta_txt,
        "gate": gate,
        "gate_rule": "PROTOCOL_ROLLBACK_ON_GATE_BREACH_20261217 (|RF2 hold jump| <= 5%, healing==0, 3/3 holes untouched)",
    }
    Path(a.out_json).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
