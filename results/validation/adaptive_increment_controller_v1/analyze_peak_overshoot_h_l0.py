#!/usr/bin/env python3
"""Quantify crack-tip / initiation-zone mesh spacing h relative to phase-field length scale l0
across Method C Cases 1-4 (donor mesh & peak-cycle mesh) and evaluate the Bourdin-Francfort-Marigo
(2008) discrete effective-toughness factor Gc_eff / Gc = 1 + h / (2*l0) and LEFM peak-force scaling
proxy sqrt(1 + h / (2*l0)).

Read-only analysis of local .inp decks; zero HPC jobs.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
PKG = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"

OUT_JSON = HERE / "PEAK_OVERSHOOT_H_L0_ANALYSIS_20261219.json"


def sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def parse_inp_mesh(inp_path: Path) -> tuple[dict[int, tuple[float, float]], list[tuple[str, list[int]]]]:
    nodes: dict[int, tuple[float, float]] = {}
    elems: list[tuple[str, list[int]]] = []
    mode = None
    cur_type = ""
    with inp_path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            ln = raw.strip()
            if not ln or ln.startswith("**"):
                continue
            if ln.startswith("*"):
                up = ln.upper()
                if up.startswith("*NODE") and "OUTPUT" not in up and "PRINT" not in up and "FILE" not in up:
                    mode = "NODE"
                elif up.startswith("*ELEMENT"):
                    mode = "ELEM"
                    # parse TYPE=
                    cur_type = ""
                    for tok in up.split(","):
                        if "TYPE=" in tok:
                            cur_type = tok.split("=", 1)[1].strip()
                else:
                    mode = None
                continue
            if mode == "NODE":
                parts = [p.strip() for p in ln.split(",") if p.strip()]
                if len(parts) >= 3:
                    nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
            elif mode == "ELEM":
                # Keep only physical displacement/phase UEL elements U1/U3 (ignore U2/U4/CPE duplicates)
                if cur_type not in ("U1", "U3"):
                    continue
                parts = [p.strip() for p in ln.split(",") if p.strip()]
                if len(parts) >= 4:
                    elems.append((cur_type, [int(x) for x in parts[1:]]))
    return nodes, elems


def local_h_stats(
    nodes: dict[int, tuple[float, float]],
    elems: list[tuple[str, list[int]]],
    center: tuple[float, float],
    radius: float,
    l0: float,
) -> dict:
    cx, cy = center
    hs = []
    n_q4 = n_t3 = 0
    for etype, conn in elems:
        pts = np.array([nodes[n] for n in conn], dtype=float)
        cent = pts.mean(axis=0)
        if math.hypot(cent[0] - cx, cent[1] - cy) <= radius:
            edges = []
            m = len(pts)
            for i in range(m):
                p1, p2 = pts[i], pts[(i + 1) % m]
                edges.append(float(np.hypot(p2[0] - p1[0], p2[1] - p1[1])))
            # Characteristic element size h = mean edge length (standard isotropic proxy)
            hs.append(float(np.mean(edges)))
            if etype == "U1":
                n_q4 += 1
            else:
                n_t3 += 1
    if not hs:
        return {"n_elems_in_roi": 0}
    arr = np.array(hs)
    h_med = float(np.median(arr))
    h_mean = float(np.mean(arr))
    h_min = float(np.min(arr))
    h_p90 = float(np.percentile(arr, 90))
    # Also compute theoretical Bourdin-Francfort-Marigo AT2 scaling using median h and mean h
    def bfm(h: float) -> dict:
        ratio = h / (2.0 * l0)
        gc_eff_mult = 1.0 + ratio
        return {
            "h_over_l0": round(h / l0, 4),
            "h_over_2l0": round(ratio, 4),
            "gc_eff_multiplier": round(gc_eff_mult, 4),
            "sqrt_gc_eff_multiplier": round(math.sqrt(gc_eff_mult), 4),
            "sqrt_peak_overshoot_pct": round((math.sqrt(gc_eff_mult) - 1.0) * 100.0, 2),
        }
    return {
        "n_elems_in_roi": len(hs),
        "n_q4_in_roi": n_q4,
        "n_t3_in_roi": n_t3,
        "roi_center_mm": [cx, cy],
        "roi_radius_mm": radius,
        "h_min_mm": round(h_min, 6),
        "h_median_mm": round(h_med, 6),
        "h_mean_mm": round(h_mean, 6),
        "h_p90_mm": round(h_p90, 6),
        "bfm_at_median_h": bfm(h_med),
        "bfm_at_mean_h": bfm(h_mean),
        "bfm_at_min_h": bfm(h_min),
    }


def main() -> int:
    # Exact donor/peak-cycle decks for Cases 1-4 (Method C)
    cases = [
        {
            "case": "Case 1",
            "l0_mm": 0.0075,
            "roi_desc": "Notch tip (0.50, 0.50), r=3*l0=0.0225 mm",
            "center": (0.50, 0.50),
            "radius": 0.0225,
            "normal_ref": {"job": "1430160", "status": "complete", "elems": 30056, "peak_kN": 0.79323279, "peak_u2_mm": 0.0062445714},
            "method_a_ref": {"job": "1430211", "status": "complete", "elems": 20193, "peak_kN": 0.81833535, "peak_u2_mm": 0.006512},
            "method_c_peak": {"label": "C05 (1429989)", "peak_kN": 1.0329588, "peak_u2_mm": 0.008434, "peak_err_vs_normal_pct": 30.22},
            "method_c_donor_cutoff": {"rf2_kN": 0.89449213, "u2_mm": 0.0069337143, "above_normal_peak_pct": 12.77},
            "decks": {
                "donor_c00": PKG / "P0_case1_c00_exp5_r2_donor_v7_entryq/solve/PK_C1_C00_EXP5R2_DONOR_V7.inp",
                "c01_first_remesh": PKG / "P0_case1_c01_exp5_r2_r125_nols_u00693_entryq/solve/PK_C1_C01_R125_NOLS_U00693.inp",
                "c05_peak_cycle": PKG / "P0_case1_c05_exp5_r2_r125_nols_u00843_entryq/solve/PK_C1_C05_R125_NOLS_U00843.inp",
            },
        },
        {
            "case": "Case 2",
            "l0_mm": 0.0075,
            "roi_desc": "Notch tip (0.50, 0.50), r=3*l0=0.0225 mm",
            "center": (0.50, 0.50),
            "radius": 0.0225,
            "normal_ref": {"job": "1429992 (partial; 1430228 running)", "status": "incomplete_wall_limited", "elems": 50024, "peak_kN": 0.54471624, "peak_u2_mm": 0.0051608363},
            "method_a_ref": {"job": "1430215", "status": "complete", "elems": 17280, "peak_kN": 0.60830435, "peak_u2_mm": 0.0059081429},
            "method_c_peak": {"label": "C03 (1429901)", "peak_kN": 0.63983094, "peak_u2_mm": 0.0061, "peak_err_vs_normal_partial_pct": 17.46},
            "decks": {
                "donor_c00": PKG / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp",
                "c01_first_remesh": PKG / "P1_case2_c01_exp5_r2_r125_nols_u0055_entryq/solve/PK_C2_C01_R125_NOLS_U0055.inp",
                "c03_peak_cycle": PKG / "P1_case2_c03_exp5_r2_r125_nols_u0058_entryq/solve/PK_C2_C03_R125_NOLS_U0058.inp",
            },
        },
        {
            "case": "Case 3",
            "l0_mm": 0.285,
            "roi_desc": "Notch tip (10.0, 70.0), r=3*l0=0.855 mm",
            "center": (10.0, 70.0),
            "radius": 0.855,
            "normal_ref": {"job": "1430156 (running Riks; matches 1429990)", "status": "running_partial", "elems": 220566, "peak_kN": 4.2319109, "peak_u2_mm": 0.054704788},
            "method_a_ref": {"job": "1430217 (Exit 247; 1430273 queued)", "status": "incomplete_wall_limited", "elems": 45009, "peak_kN": 4.7236657, "peak_u2_mm": 0.067481301},
            "method_c_peak": {"label": "C06L S2 Inc42 (1430240)", "peak_kN": 5.3685537, "peak_u2_mm": 0.0869221, "peak_err_vs_normal_partial_pct": 26.86},
            "decks": {
                "donor_c00": PKG / "P3_case3_c00_exp5_r2_donor_v1_entryq/solve/PK_C3_C00_EXP5R2_DONOR_V1.inp",
                "c01_first_remesh": PKG / "P3_case3_c01_exp5_r2_conf_u045735_entryq/solve/PK_C3_C01_EXP5R2_CONF_U045735.inp",
                "c06l_peak_cycle": PKG / "P3_case3_c06l_exp5_r2_long_u300000_entryq/solve/PK_C3_C06L_EXP5R2_LONG_U300000.inp",
            },
        },
        {
            "case": "Case 4",
            "l0_mm": 0.0080,
            "roi_desc": "Initiation region (Hole 4 rim proxy, max-d node at C01: 0.7462, 0.5809), r=3*l0=0.024 mm",
            "center": (0.746194, 0.580866),
            "radius": 0.024,
            "normal_ref": {"job": "1429968 (partial; 1430043 running)", "status": "incomplete_wall_limited", "elems": 155054, "peak_kN": 0.74059965, "peak_u2_mm": 0.0058325145},
            "method_a_ref": {"job": "1430218", "status": "complete", "elems": 15411, "peak_kN": 0.72589966, "peak_u2_mm": 0.0057239563},
            "method_c_peak": {"label": "V7C donor S1 Inc733 (1429962)", "peak_kN": 0.74828066, "peak_u2_mm": 0.0056496543, "peak_err_vs_normal_partial_pct": 1.04},
            "decks": {
                "donor_c00": PKG / "P2_case4_exp5_r2_seven_hole_v7c_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V7C.inp",
                "c01_first_remesh": PKG / "P2_case4_c01_exp5_r2_conf_u00565_entryq/solve/PK_C4_C01_EXP5R2_CONF_U00565.inp",
            },
        },
    ]

    results = []
    for spec in cases:
        rec = {
            "case": spec["case"],
            "l0_mm": spec["l0_mm"],
            "roi_desc": spec["roi_desc"],
            "normal_ref": spec["normal_ref"],
            "method_a_ref": spec["method_a_ref"],
            "method_c_peak": spec["method_c_peak"],
            "meshes": {},
        }
        if "method_c_donor_cutoff" in spec:
            rec["method_c_donor_cutoff"] = spec["method_c_donor_cutoff"]
        for mname, mpath in spec["decks"].items():
            if not mpath.is_file():
                # Search for matching .inp in packages dir if name slightly differs
                rec["meshes"][mname] = {"missing": str(mpath)}
                print(f"MISSING {spec['case']} {mname}: {mpath}")
                continue
            nodes, elems = parse_inp_mesh(mpath)
            st = local_h_stats(nodes, elems, spec["center"], spec["radius"], spec["l0_mm"])
            rec["meshes"][mname] = {
                "path": str(mpath.relative_to(ROOT)),
                "sha256": sha256_upper(mpath),
                "total_nodes": len(nodes),
                "total_phys_elems": len(elems),
                **st,
            }
            print(
                f"{spec['case']} {mname}: elems={len(elems)} roi={st.get('n_elems_in_roi')} "
                f"h_med={st.get('h_median_mm')} (h/l0={st.get('bfm_at_median_h',{}).get('h_over_l0')}) "
                f"BFM_Gc={st.get('bfm_at_median_h',{}).get('gc_eff_multiplier')} "
                f"sqrt_err={st.get('bfm_at_median_h',{}).get('sqrt_peak_overshoot_pct')}%"
            )
        results.append(rec)

    payload = {
        "schema": "PEAK_OVERSHOOT_H_L0_ANALYSIS_V1",
        "generated_by_model": "Gemini Helium (High)",
        "hpc_submissions": 0,
        "formula_note": (
            "Bourdin-Francfort-Marigo (2008) AT2 regularization numerical toughness factor: "
            "Gc_eff = Gc * (1 + h / (2 * l0)). Under linear-elastic fracture mechanics (LEFM) scaling "
            "F_peak ~ sqrt(E * Gc_eff / a), the coarse-mesh peak-force multiplier scales as sqrt(1 + h / (2 * l0)). "
            "This formula is a first-order analytical estimate for uniform element size h; it is NOT an exact "
            "predictor for graded non-uniform Q4+T3 meshes, multi-hole geometries, or finite-size notch effects."
        ),
        "cases": results,
    }
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"WROTE {OUT_JSON.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
