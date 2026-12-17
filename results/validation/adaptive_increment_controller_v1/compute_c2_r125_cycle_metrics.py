#!/usr/bin/env python3
"""Compute per-cycle Case 2 R125 NOLS continuity/healing/tip metrics from harvested Abaqus evidence.

Metric definitions match build_priority6_and_report_pack.py (_load_c01_r2_states / _load_c02_states):
- s1_1     = Step-1 Hold inc 1 (first accepted hold increment)  -> "transfer inc1" jump source
- s1_end   = Step-1 Hold terminal
- s2_end   = Step-2 Advance terminal (donor for the next cycle)
Jumps are relative to the previous cycle's Step-2 terminal values.
"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
THIS = Path(__file__).resolve().parent
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
for p in (str(ROOT), str(THIS), str(V2)):
    if p not in sys.path:
        sys.path.insert(0, p)

import adaptive_increment_controller as aic  # noqa: E402
import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import isolated_transfer_driver_v2 as itd2  # noqa: E402
import offline_solver_harness as osh  # noqa: E402
import transfer_gap_tg06_posm_candidate as cand  # noqa: E402

GEMINI_SCRATCH = Path(r"C:\Users\pruth\.gemini\antigravity-cli\brain\e0c47d0c-13c7-445f-8480-fd020fd3b95a\scratch")
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"

# C00 baseline (1429595.mmaster02 Step-1 inc 190 prefix) from committed HND-020 report (DIRECTLY_VERIFIED there).
C00_DONOR = {
    "pbs_job_id": "1429595.mmaster02",
    "elems": 2906, "q4": 2801, "t3": 105,
    "u2_mm": 0.0055014286,
    "max_d": 0.30448127,
    "rf2_end_kN": 0.5900127863060287,
    "e_el_end_kNmm": 0.001622846618888378,
    "e_fr_end_kNmm": 5.448025293844554e-05,
}

CYCLES = [
    {
        "cycle": 1, "label": "C01_R125_NOLS", "pbs_job_id": "1429893.mmaster02", "dc_job_id": "1429892.mmaster02",
        "ev_dir": str(GEMINI_SCRATCH / "ev_1429893"),
        "inp": str(PKG_BASE / "P1_case2_c01_exp5_r2_r125_nols_u0055_entryq/solve/PK_C2_C01_R125_NOLS_U0055.inp"),
        "pkg_summary": str(PKG_BASE / "P1_case2_c01_exp5_r2_r125_nols_u0055_entryq/PACKAGE_BUILD_SUMMARY.json"),
    },
    {
        "cycle": 2, "label": "C02_R125_NOLS", "pbs_job_id": "1429895.mmaster02", "dc_job_id": "1429894.mmaster02",
        "ev_dir": str(GEMINI_SCRATCH / "ev_1429895"),
        "inp": str(PKG_BASE / "P1_case2_c02_exp5_r2_r125_nols_u00565_entryq/solve/PK_C2_C02_R125_NOLS_U00565.inp"),
        "pkg_summary": str(PKG_BASE / "P1_case2_c02_exp5_r2_r125_nols_u00565_entryq/PACKAGE_BUILD_SUMMARY.json"),
    },
    {
        "cycle": 3, "label": "C03_R125_NOLS", "pbs_job_id": "1429901.mmaster02", "dc_job_id": "1429900.mmaster02",
        "ev_dir": str(ROOT / "scratchpad/c2_nols_ev/ev_1429901"),
        "inp": str(PKG_BASE / "P1_case2_c03_exp5_r2_r125_nols_u0058_entryq/solve/PK_C2_C03_R125_NOLS_U0058.inp"),
        "pkg_summary": str(PKG_BASE / "P1_case2_c03_exp5_r2_r125_nols_u0058_entryq/PACKAGE_BUILD_SUMMARY.json"),
    },
    {
        "cycle": 4, "label": "C04_R125_NOLS", "pbs_job_id": "1429906.mmaster02", "dc_job_id": "1429905.mmaster02",
        "ev_dir": str(ROOT / "scratchpad/c2_nols_ev/ev_1429906"),
        "inp": str(PKG_BASE / "P1_case2_c04_exp5_r2_r125_nols_u0061_entryq/solve/PK_C2_C04_R125_NOLS_U0061.inp"),
        "pkg_summary": str(PKG_BASE / "P1_case2_c04_exp5_r2_r125_nols_u0061_entryq/PACKAGE_BUILD_SUMMARY.json"),
    },
    {
        "cycle": 5, "label": "C05C_R125_NOLS_HOLD_DIAGNOSTIC", "pbs_job_id": "1429912.mmaster02", "dc_job_id": "1429911.mmaster02",
        "ev_dir": str(ROOT / "scratchpad/c2_nols_ev/ev_1429912"),
        "inp": str(PKG_BASE / "P1_case2_c05c_exp5_r2_r125_nols_u0064_entryq/solve/PK_C2_C05C_R125_NOLS_U0064.inp"),
        "pkg_summary": str(PKG_BASE / "P1_case2_c05c_exp5_r2_r125_nols_u0064_entryq/PACKAGE_BUILD_SUMMARY.json"),
    },
    {
        "cycle": 6, "label": "C06_R125_NOLS_HOLD_DIAGNOSTIC", "pbs_job_id": "1429954.mmaster02", "dc_job_id": "1429953.mmaster02",
        "ev_dir": str(ROOT / "scratchpad/c2_nols_ev/ev_1429954"),
        "inp": str(PKG_BASE / "P1_case2_c06_exp5_r2_r125_nols_u0067_entryq/solve/PK_C2_C06_R125_NOLS_U0067.inp"),
        "pkg_summary": str(PKG_BASE / "P1_case2_c06_exp5_r2_r125_nols_u0067_entryq/PACKAGE_BUILD_SUMMARY.json"),
    },
    {
        "cycle": 7, "label": "C07_R125_NOLS", "pbs_job_id": "1429956.mmaster02", "dc_job_id": "1429955.mmaster02",
        "ev_dir": str(ROOT / "scratchpad/c2_nols_ev/ev_1429956"),
        "inp": str(PKG_BASE / "P1_case2_c07_exp5_r2_r125_nols_u0070_entryq/solve/PK_C2_C07_R125_NOLS_U0070.inp"),
        "pkg_summary": str(PKG_BASE / "P1_case2_c07_exp5_r2_r125_nols_u0070_entryq/PACKAGE_BUILD_SUMMARY.json"),
    },
    {
        "cycle": 8, "label": "C08_R125_NOLS_POSTHOLE", "pbs_job_id": "1429959.mmaster02", "dc_job_id": "1429958.mmaster02",
        "ev_dir": str(ROOT / "scratchpad/c2_nols_ev/ev_1429959"),
        "inp": str(PKG_BASE / "P1_case2_c08_exp5_r2_r125_nols_u0073_entryq/solve/PK_C2_C08_R125_NOLS_U0073.inp"),
        "pkg_summary": str(PKG_BASE / "P1_case2_c08_exp5_r2_r125_nols_u0073_entryq/PACKAGE_BUILD_SUMMARY.json"),
    },
]


def load_cycle(spec, prev_end: dict) -> dict:
    ev = Path(spec["ev_dir"])
    inp = Path(spec["inp"])
    job = spec["pbs_job_id"].split(".")[0]

    mesh = sixg.parse_case1_inp_mesh(inp)
    nphys = len(mesh["quads"]) + len(mesh["tris"])
    dat_name = next(ev.glob("*.dat"))
    dat_incs = sixg.g0a.parse_dat_increments(dat_name)
    odb = json.loads(gzip.decompress((ev / "odb_extract.json.gz").read_bytes()))
    qstat = json.loads((ev / "qstat_xf_job.json").read_text(encoding="utf-8"))

    m_model = aic.MeshModel(
        nodes=mesh["nodes"], quads=mesh["quads"], tris=mesh["tris"],
        n_top=set(mesh["n_top"]), n_bottom=set(mesh["n_bottom"]), n_pin=set(mesh["n_pin"]),
        elem_levels={e: 0 for e in list(mesh["quads"]) + list(mesh["tris"])},
        parent_map={}, hanging_ties=[], slit_y=0.50, slit_a0=0.50,
    )

    def _eval_frame(step_i: int, inc_i: int, fr_obj: dict) -> dict:
        rec = dat_incs[(step_i, inc_i)]
        u = {int(n): (float(v[0]), float(v[1])) for n, v in rec["phys"].items()}
        d = {int(n): max(0.0, min(1.0, float(rec["phys"][n][2]))) for n in sorted(mesh["nodes"])}
        mech = cand.compute_receiver_gp_mechanics_and_energies(
            receiver_mesh=itd2._mesh_to_transfer_dict(m_model),
            u_nodal=u, d_nodal=d,
            E_GPa=osh.E_GPA, nu=osh.NU, Gc=osh.GC, l0=osh.L0, k_res=osh.K_RES,
        )
        sdv1 = [float(r[2]) for r in fr_obj["sdvs"]["SDV1"]]
        sdv2 = [float(r[2]) for r in fr_obj["sdvs"]["SDV2"]]
        return {
            "step": step_i, "inc": inc_i,
            "u2_mm": float(rec["rp"]["u2"]),
            "rf2_kN": float(rec["rp"]["rf2"]),
            "e_el_kNmm": float(mech["elastic_energy_degraded"]),
            "e_fr_kNmm": float(mech["fracture_energy_at2"]),
            "max_d_nodal": float(max(d.values())),
            "max_sdv1": float(max(sdv1)),
            "max_sdv2": float(max(sdv2)),
            "d_node": d,
        }

    s1_1 = _eval_frame(1, 1, odb["steps"][0]["frames"][1])
    s1_end = _eval_frame(1, int(odb["steps"][0]["frames"][-1]["increment"]), odb["steps"][0]["frames"][-1])
    s2_end = _eval_frame(2, int(odb["steps"][1]["frames"][-1]["increment"]), odb["steps"][1]["frames"][-1])

    prev_d, prev_h = None, None
    min_dd, min_dh = 0.0, 0.0
    heal_d_gt_1e8, heal_h_gt_1e12 = 0, 0
    n_frames = 0
    for st in odb["steps"]:
        for fr in st["frames"]:
            if int(fr["increment"]) == 0:
                continue
            n_frames += 1
            cur_d = {(int(r[0]), int(r[1])): float(r[2]) for r in fr["sdvs"]["SDV1"]}
            cur_h = {(int(r[0]), int(r[1])): float(r[2]) for r in fr["sdvs"]["SDV2"]}
            if prev_d is not None and set(cur_d.keys()) == set(prev_d.keys()):
                dd = min(cur_d[k] - prev_d[k] for k in cur_d)
                dh = min(cur_h[k] - prev_h[k] for k in cur_h)
                min_dd = min(min_dd, dd)
                min_dh = min(min_dh, dh)
                if dd < -1.0e-8:
                    heal_d_gt_1e8 += 1
                if dh < -1.0e-12:
                    heal_h_gt_1e12 += 1
            prev_d, prev_h = cur_d, cur_h

    term_state = aic.CommittedState(
        ext_step=s2_end["inc"], remesh_cycle=spec["cycle"], u_ext_mm=s2_end["u2_mm"],
        u_disp={n: (0.0, 0.0) for n in mesh["nodes"]}, d_node=s2_end["d_node"], d_elem={}, gp_h={},
        d_lb={}, d_ub={}, rf2_kN=s2_end["rf2_kN"], rf2_top_kN=s2_end["rf2_kN"], rf2_bot_kN=-s2_end["rf2_kN"],
        e_elastic_kNmm=s2_end["e_el_kNmm"], e_fracture_kNmm=s2_end["e_fr_kNmm"],
        mesh=m_model, cumulative_internal_incs=s2_end["inc"], cumulative_internal_iters=0, cumulative_internal_cutbacks=0,
    )
    tip = pilot.measure_crack_tip_toward_hole(term_state, d_thr=0.50)

    uel_rows = []
    uel_csv = ev / "uel_energy_balance.csv"
    if uel_csv.is_file():
        lines = [l.strip() for l in uel_csv.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip()]
        if len(lines) > 1:
            uel_rows = lines

    # Step-1 and Step-2 accepted increment counts from .sta
    sta_path = next(ev.glob("*.sta"))
    sta_txt = sta_path.read_text(encoding="utf-8", errors="replace")
    sta_completed = "THE ANALYSIS HAS COMPLETED SUCCESSFULLY" in sta_txt

    out = {
        "cycle": spec["cycle"],
        "label": spec["label"],
        "pbs_job_id": spec["pbs_job_id"],
        "dc_pbs_job_id": spec["dc_job_id"],
        "ev_dir": str(ev),
        "inp": str(inp),
        "elems": nphys,
        "q4": len(mesh["quads"]),
        "t3": len(mesh["tris"]),
        "n_nodes": len(mesh["nodes"]),
        "hanging_ties": 0,
        "u2_start_mm": round(s1_1["u2_mm"], 7),
        "u2_end_mm": round(s2_end["u2_mm"], 7),
        "max_d_before": round(float(prev_end["max_d"]), 6),
        "max_d_after_hold": round(s1_end["max_d_nodal"], 6),
        "max_d_end": round(s2_end["max_d_nodal"], 6),
        "rf2_transfer_inc1_jump_pct": round((s1_1["rf2_kN"] / prev_end["rf2_end_kN"] - 1.0) * 100.0, 4),
        "rf2_hold_end_jump_pct": round((s1_end["rf2_kN"] / prev_end["rf2_end_kN"] - 1.0) * 100.0, 4),
        "e_el_hold_end_jump_pct": round((s1_end["e_el_kNmm"] / prev_end["e_el_end_kNmm"] - 1.0) * 100.0, 4),
        "e_fr_hold_end_jump_pct": round((s1_end["e_fr_kNmm"] / prev_end["e_fr_end_kNmm"] - 1.0) * 100.0, 4),
        "rf2_end_kN": s2_end["rf2_kN"],
        "e_el_end_kNmm": s2_end["e_el_kNmm"],
        "e_fr_end_kNmm": s2_end["e_fr_kNmm"],
        "d_healing_count": heal_d_gt_1e8,
        "h_healing_count": heal_h_gt_1e12,
        "min_dd": min_dd,
        "min_dh": min_dh,
        "n_frames_post_hold": n_frames,
        "tip_xy_mm": tip.get("tip_closest_hole_xy") or [tip.get("tip_x"), tip.get("tip_y")],
        "tip_max_x_xy_mm": tip.get("tip_max_x_xy"),
        "n_nodes_ge_0.5": tip.get("n_nodes_ge_thr"),
        "tip_to_hole_rim_mm": tip.get("dist_to_hole_rim_mm"),
        "sta_completed_successfully": sta_completed,
        "exit_status": int(qstat.get("Exit_status", -1)),
        "job_state": qstat.get("job_state"),
        "pbs_walltime": qstat.get("resources_used", {}).get("walltime"),
        "pbs_cput": qstat.get("resources_used", {}).get("cput"),
        "uel_energy_balance_last_row": uel_rows[-1] if uel_rows else None,
        "dat_file": dat_name.name,
        "sta_file": sta_path.name,
    }
    return out


def main() -> int:
    prev = dict(C00_DONOR)
    prev["max_d"] = C00_DONOR["max_d"]
    results = []
    for spec in CYCLES:
        m = load_cycle(spec, prev)
        results.append(m)
        prev = {
            "max_d": m["max_d_end"],
            "rf2_end_kN": m["rf2_end_kN"],
            "e_el_end_kNmm": m["e_el_end_kNmm"],
            "e_fr_end_kNmm": m["e_fr_end_kNmm"],
        }
        print(json.dumps({k: m[k] for k in (
            "label", "elems", "q4", "t3", "u2_start_mm", "u2_end_mm", "max_d_before", "max_d_after_hold",
            "max_d_end", "rf2_transfer_inc1_jump_pct", "rf2_hold_end_jump_pct", "e_el_hold_end_jump_pct",
            "e_fr_hold_end_jump_pct", "rf2_end_kN", "d_healing_count", "h_healing_count",
            "tip_xy_mm", "tip_to_hole_rim_mm", "exit_status", "pbs_walltime"
        )}))
    out_path = THIS / "C2_R125_NOLS_CYCLE_METRICS.json"
    out_path.write_text(json.dumps({
        "schema": "C2_R125_NOLS_CYCLE_METRICS_V1",
        "cycles": results,
        "baseline_c00": C00_DONOR,
    }, indent=2) + "\n", encoding="utf-8")
    print("WROTE", out_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
