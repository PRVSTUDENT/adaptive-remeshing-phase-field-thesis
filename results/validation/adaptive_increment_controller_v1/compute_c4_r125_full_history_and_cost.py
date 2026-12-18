#!/usr/bin/env python3
"""Generate Case 4 (Seven-Hole) stitched causal full-history CSV, cost accounting JSON, and load-displacement plot."""
from __future__ import annotations

import csv
import json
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


def main() -> int:
    stages = [
        {
            "cycle": 0, "label": "V7C_DONOR", "elems": 2566,
            "dc_pbs": "1429961.mmaster02", "solve_pbs": "1429962.mmaster02",
            "pkg": "P2_case4_exp5_r2_seven_hole_v7c_entryq", "cutoff": (1, 733),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1429962", "accepted": True,
        },
        {
            "cycle": 1, "label": "C4_C01", "elems": 3686,
            "dc_pbs": "1430000.mmaster02", "solve_pbs": "1430001.mmaster02",
            "pkg": "P2_case4_c01_exp5_r2_conf_u00565_entryq", "cutoff": (2, 20),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430001", "accepted": True,
        },
        {
            "cycle": 2, "label": "C4_C02", "elems": 5622,
            "dc_pbs": "1430002.mmaster02", "solve_pbs": "1430003.mmaster02",
            "pkg": "P2_case4_c02_exp5_r2_conf_u00585_entryq", "cutoff": (2, 50),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430003", "accepted": True,
        },
        {
            "cycle": 3, "label": "C4_C03", "elems": 6623,
            "dc_pbs": "1430007.mmaster02", "solve_pbs": "1430008.mmaster02",
            "pkg": "P2_case4_c03_exp5_r2_conf_u00610_entryq", "cutoff": (2, 140),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430008", "accepted": True,
        },
        {
            "cycle": 4, "label": "C4_C04_A1_REJECTED", "elems": 7510,
            "dc_pbs": "1430015.mmaster02", "solve_pbs": "1430016.mmaster02",
            "pkg": "P2_case4_c04_exp5_r2_conf_u00690_entryq", "cutoff": None,
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430016", "accepted": False,
        },
        {
            "cycle": 4, "label": "C4_C04B", "elems": 7526,
            "dc_pbs": "1430151.mmaster02", "solve_pbs": "1430152.mmaster02",
            "pkg": "P2_case4_c04b_exp5_r2_conf_u00680_entryq", "cutoff": (2, 180),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430152", "accepted": True,
        },
        {
            "cycle": 5, "label": "C4_C05", "elems": 8201,
            "dc_pbs": "1430157.mmaster02", "solve_pbs": "1430158.mmaster02",
            "pkg": "P2_case4_c05_exp5_r2_conf_u00770_entryq", "cutoff": (2, 300),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430158", "accepted": True,
        },
        {
            "cycle": 6, "label": "C4_C06", "elems": 8201,
            "dc_pbs": "1430161.mmaster02", "solve_pbs": "1430162.mmaster02",
            "pkg": "P2_case4_c06_exp5_r2_conf_u00920_entryq", "cutoff": (2, 330),
            "ev": ROOT / "scratchpad/c2_nols_ev/ev_1430162", "accepted": True,
        },
    ]

    csv_rows: List[Dict[str, Any]] = []
    cost_rows: List[Dict[str, Any]] = []
    total_dc_wall = 0.0
    total_solve_wall = 0.0
    total_dc_cput = 0.0
    total_solve_cput = 0.0
    accepted_solve_wall = 0.0
    accepted_solve_cput = 0.0

    for st in stages:
        dc_qtxt = PKG_BASE / st["pkg"] / f"dc/evidence/{st['dc_pbs']}/qstat_xf_{st['dc_pbs']}.txt"
        sv_qtxt = PKG_BASE / st["pkg"] / f"solve/evidence/{st['solve_pbs']}/qstat_xf.txt"
        dc_info = _parse_qstat_txt(dc_qtxt) if dc_qtxt.is_file() else {}
        sv_info = _parse_qstat_txt(sv_qtxt) if sv_qtxt.is_file() else {}
        dc_w = float(dc_info.get("wall_sec", 0.0))
        dc_c = float(dc_info.get("cput_sec", 0.0))
        sv_w = float(sv_info.get("wall_sec", 0.0))
        sv_c = float(sv_info.get("cput_sec", 0.0))
        total_dc_wall += dc_w
        total_dc_cput += dc_c
        total_solve_wall += sv_w
        total_solve_cput += sv_c
        if st["accepted"]:
            accepted_solve_wall += sv_w
            accepted_solve_cput += sv_c

        cost_rows.append({
            "cycle": st["cycle"],
            "label": st["label"],
            "accepted": st["accepted"],
            "elems": st["elems"],
            "dc_pbs": st["dc_pbs"],
            "dc_exit": dc_info.get("exit_status"),
            "dc_walltime": dc_info.get("resources_used.walltime"),
            "dc_wall_sec": dc_w,
            "dc_cput_sec": dc_c,
            "solve_pbs": st["solve_pbs"],
            "solve_exit": sv_info.get("exit_status"),
            "solve_walltime": sv_info.get("resources_used.walltime"),
            "solve_wall_sec": sv_w,
            "solve_cput_sec": sv_c,
            "solve_mem_kb": sv_info.get("mem_kb"),
            "causal_cutoff": st["cutoff"],
        })

        if not st["accepted"] or st["cutoff"] is None:
            continue
        dat_path = next(st["ev"].glob("*.dat"))
        dat_incs = sixg.g0a.parse_dat_increments(dat_path)
        max_s, max_i = st["cutoff"]
        for (s_no, i_no) in sorted(dat_incs):
            if (s_no, i_no) > (max_s, max_i):
                continue
            rec = dat_incs[(s_no, i_no)]
            max_d = max(float(v[2]) for v in rec["phys"].values())
            phase = "RAMP" if st["cycle"] == 0 else ("HOLD" if s_no == 1 else "ADVANCE")
            csv_rows.append({
                "cycle": st["cycle"],
                "label": st["label"],
                "job_id": st["solve_pbs"],
                "phase": phase,
                "step": s_no,
                "inc": i_no,
                "u2_mm": f"{float(rec['rp']['u2']):.8f}",
                "rf2_kN": f"{float(rec['rp']['rf2']):.8f}",
                "max_d": f"{max_d:.6f}",
                "elems": st["elems"],
            })

    csv_out = THIS / "C4_R125_NOLS_FULL_HISTORY.csv"
    with csv_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["cycle", "label", "job_id", "phase", "step", "inc", "u2_mm", "rf2_kN", "max_d", "elems"])
        w.writeheader()
        w.writerows(csv_rows)

    cost_out = THIS / "C4_R125_NOLS_COST_ACCOUNTING.json"
    cost_payload = {
        "schema": "METHOD_C_CASE4_COST_ACCOUNTING_V1",
        "branch": "exp/method-c-adaptive-increment-controller-v1-r3",
        "stages": cost_rows,
        "totals": {
            "accepted_cycles_count": sum(1 for r in cost_rows if r["accepted"]),
            "rejected_attempts_count": sum(1 for r in cost_rows if not r["accepted"]),
            "total_dc_wall_sec": round(total_dc_wall, 1),
            "total_dc_cput_sec": round(total_dc_cput, 1),
            "accepted_solve_wall_sec": round(accepted_solve_wall, 1),
            "accepted_solve_cput_sec": round(accepted_solve_cput, 1),
            "total_solve_wall_sec_incl_rollback": round(total_solve_wall, 1),
            "total_solve_cput_sec_incl_rollback": round(total_solve_cput, 1),
            "grand_total_wall_sec": round(total_dc_wall + total_solve_wall, 1),
            "grand_total_wall_min": round((total_dc_wall + total_solve_wall) / 60.0, 2),
        },
    }
    cost_out.write_text(json.dumps(cost_payload, indent=2) + "\n", encoding="utf-8")

    # Plot stitched load-displacement + element progression
    fig, ax1 = plt.subplots(figsize=(9.5, 5.2), dpi=200)
    colors = {0: "#7f7f7f", 1: "#1f77b4", 2: "#ff7f0e", 3: "#2ca02c", 4: "#9467bd", 5: "#d62728", 6: "#17becf"}
    for cyc in sorted({r["cycle"] for r in csv_rows}):
        sub = [r for r in csv_rows if r["cycle"] == cyc and r["phase"] != "HOLD"]
        if not sub:
            continue
        xs = [float(r["u2_mm"]) * 1000.0 for r in sub]
        ys = [float(r["rf2_kN"]) for r in sub]
        lbl = f"V7C donor ({sub[0]['elems']} el)" if cyc == 0 else f"C{cyc:02d} ({sub[0]['elems']} el)"
        ax1.plot(xs, ys, lw=1.8, color=colors.get(cyc, "k"), label=lbl)
    ax1.axhline(0.05 * 0.76344023, color="k", ls="--", lw=0.9, label="5% peak threshold (0.0382 kN)")
    ax1.set_xlabel("Applied vertical displacement u2 (um)")
    ax1.set_ylabel("Reaction force RF2 (kN)")
    ax1.set_title("Method C Case 4 (Seven-Hole): causal stitched load-displacement curve (V7C -> C06)")
    ax1.grid(alpha=0.25)
    ax1.legend(loc="best", fontsize=8.5)
    fig.tight_layout()
    fig.savefig(THIS / "figures/fig_c4_r125_nols_load_disp.png", bbox_inches="tight")
    fig.savefig(THIS / "figures/fig_c4_r125_nols_load_disp.pdf", bbox_inches="tight")
    plt.close(fig)
    print(f"WROTE {csv_out.name} ({len(csv_rows)} rows), {cost_out.name} (total_wall={cost_payload['totals']['grand_total_wall_min']} min)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
