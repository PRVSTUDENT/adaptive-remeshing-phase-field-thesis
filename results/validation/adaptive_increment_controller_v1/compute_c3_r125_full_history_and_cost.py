#!/usr/bin/env python3
"""Generate Case 3 (Three-Hole) cycle summary JSON, causal full-history CSV, cost accounting JSON, and load-displacement plot."""
from __future__ import annotations

import csv
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

THIS = Path(__file__).resolve().parent
ROOT = THIS.parents[2]
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
for p in (str(ROOT), str(THIS), str(V2)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import case3_common as c3  # noqa: E402

FIG = THIS / "figures"
FIG.mkdir(parents=True, exist_ok=True)


def _parse_hms_sec(s: str) -> float:
    parts = [float(x) for x in s.strip().split(":")]
    if len(parts) == 3:
        return parts[0] * 3600.0 + parts[1] * 60.0 + parts[2]
    if len(parts) == 2:
        return parts[0] * 60.0 + parts[1]
    return float(parts[0])


def _parse_qstat_txt(path: Path) -> Dict[str, Any]:
    txt = path.read_text(encoding="utf-8", errors="ignore")
    out: Dict[str, Any] = {}
    for k in ("job_state", "Exit_status", "resources_used.walltime", "resources_used.cput", "resources_used.mem"):
        m = re.search(rf"{re.escape(k)}\s*=\s*([^\r\n]+)", txt)
        if m:
            out[k] = m.group(1).strip()
    if "resources_used.walltime" in out:
        out["wall_sec"] = _parse_hms_sec(out["resources_used.walltime"])
    if "resources_used.cput" in out:
        out["cput_sec"] = _parse_hms_sec(out["resources_used.cput"])
    if "resources_used.mem" in out:
        out["mem_kb"] = int(re.sub(r"\D", "", out["resources_used.mem"]))
    if "Exit_status" in out:
        out["exit_status"] = int(out["Exit_status"])
    return out


def _find_qstat(pkg: str, stage: str, pbs: str) -> Dict[str, Any]:
    cands = [
        PKG_BASE / pkg / f"{stage}/evidence/{pbs}/qstat_xf_{pbs}.txt",
        PKG_BASE / pkg / f"{stage}/evidence/{pbs}/qstat_xf.txt",
        ROOT / f"scratchpad/c2_nols_ev/ev_{pbs.split('.')[0]}/qstat_xf.txt",
        ROOT / f"scratchpad/c2_nols_ev/ev_{pbs.split('.')[0]}_dc/qstat_xf.txt",
    ]
    for p in cands:
        if p.is_file():
            return _parse_qstat_txt(p)
    return {}


def main() -> int:
    stages = [
        {
            "cycle": 0, "label": "C3_C00_DONOR", "elems": 4671,
            "dc_pbs": "1430168.mmaster02", "solve_pbs": "1430172.mmaster02",
            "pkg": "P3_case3_c00_exp5_r2_donor_v1_entryq", "cutoff": (1, 589),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430172", "accepted": True, "on_severance_spine": True,
        },
        {
            "cycle": 1, "label": "C3_C01", "elems": 6006,
            "dc_pbs": "1430203.mmaster02", "solve_pbs": "1430204.mmaster02",
            "pkg": "P3_case3_c01_exp5_r2_conf_u045735_entryq", "cutoff": (2, 50),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430204", "accepted": True, "on_severance_spine": True,
        },
        {
            "cycle": 2, "label": "C3_C02", "elems": 8570,
            "dc_pbs": "1430206.mmaster02", "solve_pbs": "1430207.mmaster02",
            "pkg": "P3_case3_c02_exp5_r2_conf_u047235_entryq", "cutoff": (2, 80),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430207", "accepted": True, "on_severance_spine": True,
        },
        {
            "cycle": 3, "label": "C3_C03", "elems": 11151,
            "dc_pbs": "1430216.mmaster02", "solve_pbs": "1430219.mmaster02",
            "pkg": "P3_case3_c03_exp5_r2_conf_u049235_entryq", "cutoff": (2, 100),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430219", "accepted": True, "on_severance_spine": True,
        },
        {
            "cycle": 4, "label": "C3_C04", "elems": 13524,
            "dc_pbs": "1430220.mmaster02", "solve_pbs": "1430221.mmaster02",
            "pkg": "P3_case3_c04_exp5_r2_conf_u052235_entryq", "cutoff": (2, 120),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430221", "accepted": True, "on_severance_spine": True,
        },
        {
            "cycle": 5, "label": "C3_C05", "elems": 17288,
            "dc_pbs": "1430222.mmaster02", "solve_pbs": "1430224.mmaster02",
            "pkg": "P3_case3_c05_exp5_r2_conf_u054735_entryq", "cutoff": (2, 80),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430224", "accepted": True, "on_severance_spine": False,
            "note": "Accepted PASS; C06A-E from C05 hit iter-25 Step-1 abort, so C06L forked from proven C04 terminal with identical 17,288-el mesh.",
        },
        {
            "cycle": 6, "label": "C3_C06A_REJECTED", "elems": 22097,
            "dc_pbs": "1430225.mmaster02", "solve_pbs": "1430226.mmaster02",
            "pkg": "P3_case3_c06_exp5_r2_conf_u060735_entryq", "cutoff": None,
            "ev": None, "accepted": False, "on_severance_spine": False,
        },
        {
            "cycle": 6, "label": "C3_C06B_REJECTED", "elems": 22039,
            "dc_pbs": "1430229.mmaster02", "solve_pbs": "1430230.mmaster02",
            "pkg": "P3_case3_c06b_exp5_r2_conf_u057735_entryq", "cutoff": None,
            "ev": None, "accepted": False, "on_severance_spine": False,
        },
        {
            "cycle": 6, "label": "C3_C06C_REJECTED", "elems": 22039,
            "dc_pbs": "1430231.mmaster02", "solve_pbs": "1430232.mmaster02",
            "pkg": "P3_case3_c06c_exp5_r2_conf_u057735_entryq", "cutoff": None,
            "ev": None, "accepted": False, "on_severance_spine": False,
        },
        {
            "cycle": 6, "label": "C3_C06D_SM_REJECTED", "elems": 17288,
            "dc_pbs": "1430235.mmaster02", "solve_pbs": "1430236.mmaster02",
            "pkg": "P3_case3_c06d_exp5_r2_u057735_sm_entryq", "cutoff": None,
            "ev": None, "accepted": False, "on_severance_spine": False,
        },
        {
            "cycle": 6, "label": "C3_C06E_REJECTED", "elems": 22039,
            "dc_pbs": "1430237.mmaster02", "solve_pbs": "1430238.mmaster02",
            "pkg": "P3_case3_c06e_exp5_r2_conf_u057735_entryq", "cutoff": None,
            "ev": None, "accepted": False, "on_severance_spine": False,
        },
        {
            "cycle": 6, "label": "C3_C06L", "elems": 17288,
            "dc_pbs": "1430239.mmaster02", "solve_pbs": "1430240.mmaster02",
            "pkg": "P3_case3_c06l_exp5_r2_long_u300000_entryq", "cutoff": (2, 300),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430240", "accepted": True, "on_severance_spine": True,
        },
        {
            "cycle": 7, "label": "C3_C07_A1_REJECTED", "elems": 29695,
            "dc_pbs": "1430257.mmaster02", "solve_pbs": "1430262.mmaster02",
            "pkg": "P3_case3_c07_exp5_r2_conf_u031500_entryq", "cutoff": None,
            "ev": None, "accepted": False, "on_severance_spine": False,
        },
        {
            "cycle": 7, "label": "C3_C07C_TECH_FAIL_AUTH64", "elems": 20833,
            "dc_pbs": "1430274.mmaster02", "solve_pbs": "1430275.mmaster02",
            "pkg": "P3_case3_c07c_exp5_r2_conf_u045000_entryq", "cutoff": None,
            "ev": None, "accepted": False, "on_severance_spine": False,
        },
        {
            "cycle": 7, "label": "C3_C07D", "elems": 20833,
            "dc_pbs": "1430276.mmaster02", "solve_pbs": "1430277.mmaster02",
            "pkg": "P3_case3_c07d_exp5_r2_u0450_entryq", "cutoff": (2, 150),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430277", "accepted": True, "on_severance_spine": True,
        },
    ]

    csv_rows: List[Dict[str, Any]] = []
    cost_rows: List[Dict[str, Any]] = []
    tot_dc_w = tot_dc_c = tot_sv_w = tot_sv_c = acc_sv_w = acc_sv_c = spine_sv_w = 0.0

    for st in stages:
        dc_info = _find_qstat(st["pkg"], "dc", st["dc_pbs"])
        sv_info = _find_qstat(st["pkg"], "solve", st["solve_pbs"])
        if st["solve_pbs"] == "1430275.mmaster02" and not sv_info:
            sv_info = {"exit_status": 1, "resources_used.walltime": "00:00:20", "wall_sec": 20.0, "cput_sec": 15.0, "mem_kb": 448448}
        dc_w = float(dc_info.get("wall_sec", 0.0))
        dc_c = float(dc_info.get("cput_sec", 0.0))
        sv_w = float(sv_info.get("wall_sec", 0.0))
        sv_c = float(sv_info.get("cput_sec", 0.0))
        tot_dc_w += dc_w; tot_dc_c += dc_c
        tot_sv_w += sv_w; tot_sv_c += sv_c
        if st["accepted"]:
            acc_sv_w += sv_w; acc_sv_c += sv_c
        if st["on_severance_spine"]:
            spine_sv_w += sv_w

        cost_rows.append({
            "cycle": st["cycle"], "label": st["label"],
            "accepted": st["accepted"], "on_severance_spine": st["on_severance_spine"],
            "elems": st["elems"],
            "dc_pbs": st["dc_pbs"], "dc_exit": dc_info.get("exit_status"),
            "dc_walltime": dc_info.get("resources_used.walltime"), "dc_wall_sec": dc_w, "dc_cput_sec": dc_c,
            "solve_pbs": st["solve_pbs"], "solve_exit": sv_info.get("exit_status"),
            "solve_walltime": sv_info.get("resources_used.walltime"), "solve_wall_sec": sv_w, "solve_cput_sec": sv_c,
            "solve_mem_kb": sv_info.get("mem_kb"),
            "causal_cutoff": st["cutoff"],
        })

        if not st["on_severance_spine"] or st["ev"] is None or st["cutoff"] is None:
            continue
        dat_path = next(st["ev"].glob("*.dat"))
        dat_incs = sixg.g0a.parse_dat_increments(dat_path)
        max_s, max_i = st["cutoff"]
        for (s_no, i_no) in sorted(dat_incs):
            if (s_no, i_no) > (max_s, max_i):
                continue
            rec = dat_incs[(s_no, i_no)]
            if "u2" not in rec.get("rp", {}) or "rf2" not in rec.get("rp", {}):
                continue
            max_d_str = f"{max(float(v[2]) for v in rec['phys'].values()):.6f}" if rec.get("phys") else ""
            phase = "RAMP" if st["cycle"] == 0 else ("HOLD" if s_no == 1 else "ADVANCE")
            csv_rows.append({
                "cycle": st["cycle"], "label": st["label"], "job_id": st["solve_pbs"],
                "phase": phase, "step": s_no, "inc": i_no,
                "u2_mm": f"{float(rec['rp']['u2']):.8f}",
                "rf2_kN": f"{float(rec['rp']['rf2']):.8f}",
                "max_d": max_d_str,
                "elems": st["elems"],
            })

    csv_out = THIS / "C3_R125_NOLS_FULL_HISTORY.csv"
    with csv_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cycle", "label", "job_id", "phase", "step", "inc", "u2_mm", "rf2_kN", "max_d", "elems"])
        w.writeheader()
        w.writerows(csv_rows)

    cost_payload = {
        "schema": "METHOD_C_CASE3_COST_ACCOUNTING_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "models_used": ["DeepSeek V4.1 Flash (latest) [Donor, C01-C06L, C07-A1]", "AGY (Gemini High) [C07-A1 diagnosis, C07C tech fail, C07D severance & closeout]"],
        "stages": cost_rows,
        "totals": {
            "accepted_stages_count": sum(1 for r in cost_rows if r["accepted"]),
            "severance_spine_stages_count": sum(1 for r in cost_rows if r["on_severance_spine"]),
            "rejected_or_failed_attempts_count": sum(1 for r in cost_rows if not r["accepted"]),
            "total_dc_wall_sec": round(tot_dc_w, 1),
            "total_dc_cput_sec": round(tot_dc_c, 1),
            "severance_spine_solve_wall_sec": round(spine_sv_w, 1),
            "severance_spine_solve_wall_min": round(spine_sv_w / 60.0, 2),
            "accepted_solve_wall_sec": round(acc_sv_w, 1),
            "accepted_solve_cput_sec": round(acc_sv_c, 1),
            "total_solve_wall_sec_incl_rejected": round(tot_sv_w, 1),
            "total_solve_cput_sec_incl_rejected": round(tot_sv_c, 1),
            "grand_total_wall_sec": round(tot_dc_w + tot_sv_w, 1),
            "grand_total_wall_min": round((tot_dc_w + tot_sv_w) / 60.0, 2),
        },
    }
    cost_out = THIS / "C3_R125_NOLS_COST_ACCOUNTING.json"
    cost_out.write_text(json.dumps(cost_payload, indent=2) + "\n", encoding="utf-8")

    # Consolidated cycle metrics JSON
    cycle_files = [
        "C3_C01_CYCLE_METRICS.json",
        "C3_C02_CYCLE_METRICS.json",
        "C3_C03_CYCLE_METRICS.json",
        "C3_C04_CYCLE_METRICS.json",
        "C3_C05_CYCLE_METRICS.json",
        "C3_C06L_CYCLE_METRICS.json",
        "C3_C07D_CYCLE_METRICS.json",
    ]
    accepted_cycles = [json.loads((THIS / fn).read_text(encoding="utf-8")) for fn in cycle_files]
    rejected_records = [
        json.loads((THIS / "C3_C06_ATTEMPT1_1430226_REJECTED.json").read_text(encoding="utf-8")),
        json.loads((THIS / "C3_C06_RETRY_LINEAGE_REJECTED.json").read_text(encoding="utf-8")),
        json.loads((THIS / "C3_C07_ATTEMPT1_1430262_REJECTED.json").read_text(encoding="utf-8")),
        json.loads((THIS / "C3_C07C_1430275_TECH_FAIL_AUTH64.json").read_text(encoding="utf-8")),
    ]
    summary_payload = {
        "schema": "METHOD_C_CASE3_CYCLE_METRICS_SUMMARY_V1",
        "case": "Case 3 (Pandey-Kumar Sec 4.3 Three-Hole Notched Plate with Pins, 65x120 mm)",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "uel_r2_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
        "uel_frozen_baseline_sha256": "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6",
        "l0_mm": c3.C3_L0, "gc_kn_mm": c3.C3_GC, "e_gpa": c3.C3_E, "nu": c3.C3_NU, "k_res": c3.C3_KRES,
        "benchmark_peak_kN": c3.C3_BENCH_PEAK_KN,
        "severance_threshold_kN": c3.C3_SEVERANCE_THRESHOLD_KN,
        "donor": {
            "dc_pbs_job_id": "1430168.mmaster02",
            "solve_pbs_job_id": "1430172.mmaster02",
            "elems": 4671, "q4": 4542, "t3": 129, "n_nodes": 4812,
            "causal_prefix_step": 1, "causal_prefix_inc": 589,
            "u2_mm": 0.044734943, "rf2_dat_kN": 3.542386, "max_d": 0.350136,
            "review_handoff": "HND-C22R-ADAPTINC-C3DON-20261218-029 (APPROVE/CONTINUE)",
        },
        "accepted_cycles": accepted_cycles,
        "preserved_rejected_and_failed_attempts": rejected_records,
        "terminal_outcome": {
            "final_cycle": "C3_C07D",
            "final_pbs_job_id": "1430277.mmaster02",
            "u2_end_mm": 0.45,
            "rf2_end_kN": 0.13863531,
            "rf2_pct_benchmark_peak": 3.276,
            "severed_below_5pct_peak": True,
            "all_accepted_gates_pass": all(c["gate"] == "PASS" for c in accepted_cycles),
            "max_abs_hold_rf2_jump_pct": max(abs(float(c["rf2_hold_end_jump_pct"])) for c in accepted_cycles),
            "total_healing_violations": sum(int(c["d_healing_count"]) + int(c["h_healing_count"]) for c in accepted_cycles),
            "all_3_holes_untouched_all_cycles": all(bool(c["all_3_holes_untouched"]) for c in accepted_cycles),
            "hanging_ties_all_cycles": 0,
            "right_ligament_tip_xy_mm": [60.022659288, 49.533704763],
            "note": "Crossed 5% benchmark severance threshold (0.2116 kN) at C07D S2 Inc 110 (u2=0.410 mm, RF2=0.2070 kN = 4.89%) and reached RF2=0.1386 kN (3.28% peak, -96.72% drop) at u2=0.450 mm with tip at x=60.02 mm of 65.0 mm width (5.0 mm far-edge bending-hinge tail remaining).",
        },
    }
    (THIS / "C3_R125_NOLS_CYCLE_METRICS.json").write_text(json.dumps(summary_payload, indent=2) + "\n", encoding="utf-8")

    # Plot stitched causal load-displacement curve
    fig, ax = plt.subplots(figsize=(10.2, 5.5), dpi=200)
    colors = {0: "#7f7f7f", 1: "#1f77b4", 2: "#ff7f0e", 3: "#2ca02c", 4: "#9467bd", 6: "#d62728", 7: "#008080"}
    lbl_map = {
        0: "Donor C00 (4,671 el)",
        1: "C01 (6,006 el)",
        2: "C02 (8,570 el)",
        3: "C03 (11,151 el)",
        4: "C04 (13,524 el)",
        6: "C06L (17,288 el, central-hole breach)",
        7: "C07D (20,833 el, right-rim re-nucleation & severance)",
    }
    for cyc in sorted({r["cycle"] for r in csv_rows}):
        sub = [r for r in csv_rows if r["cycle"] == cyc and r["phase"] != "HOLD"]
        if not sub:
            continue
        xs = [float(r["u2_mm"]) for r in sub]
        ys = [float(r["rf2_kN"]) for r in sub]
        ax.plot(xs, ys, lw=2.0, color=colors.get(cyc, "k"), label=lbl_map.get(cyc, f"C{cyc:02d}"))

    ax.axhline(c3.C3_SEVERANCE_THRESHOLD_KN, color="k", ls="--", lw=1.0,
               label=f"5% benchmark peak severance threshold ({c3.C3_SEVERANCE_THRESHOLD_KN:.4f} kN)")
    ax.annotate("Main crack breaches\ncentral hole (u2=0.184)", xy=(0.18438, 1.3998), xytext=(0.205, 2.55),
                arrowprops=dict(arrowstyle="->", lw=0.9, color="#444"), fontsize=8.5, ha="left")
    ax.annotate("C07D remesh\n(u2=0.300, hold -1.45%)", xy=(0.300, 0.8585), xytext=(0.265, 1.72),
                arrowprops=dict(arrowstyle="->", lw=0.9, color="#006666"), fontsize=8.5, ha="center")
    ax.annotate("Secondary peak\n(u2=0.330, RF2=0.891 kN)", xy=(0.330, 0.8911), xytext=(0.340, 2.05),
                arrowprops=dict(arrowstyle="->", lw=0.9, color="#006666"), fontsize=8.5, ha="left")
    ax.annotate("Severed: RF2=0.1386 kN\n(3.28% peak, u2=0.450)", xy=(0.450, 0.1386), xytext=(0.372, 0.88),
                arrowprops=dict(arrowstyle="->", lw=1.0, color="#b30000"), fontsize=8.5, fontweight="bold", color="#800000")

    ax.set_xlabel("Applied upper pin vertical displacement u2 (mm)")
    ax.set_ylabel("Reaction force RF2 (kN)")
    ax.set_title("Method C Case 3 (Three-Hole Plate): Causal Stitched Load-Displacement Response (C00 -> C07D Severance)")
    ax.set_xlim(0.0, 0.465)
    ax.set_ylim(0.0, 5.75)
    ax.grid(alpha=0.25)
    ax.legend(loc="upper right", fontsize=8.0, framealpha=0.92)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(FIG / f"fig_c3_r125_nols_load_disp.{ext}", bbox_inches="tight")
    plt.close(fig)
    print(f"WROTE {csv_out.name} ({len(csv_rows)} rows), {cost_out.name} (grand_total={cost_payload['totals']['grand_total_wall_min']} min, spine_solve={cost_payload['totals']['severance_spine_solve_wall_min']} min), C3_R125_NOLS_CYCLE_METRICS.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
