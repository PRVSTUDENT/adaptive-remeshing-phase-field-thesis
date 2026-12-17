#!/usr/bin/env python3
"""Priority 5 flag A/B on Case 2: flag OFF (POS_M lift, default) vs flag ON (energy-consistent H projection).

Runs the same conforming receiver mesh/transfer for both variants through the unmodified
build_c2_c02_conforming_package.run_offline_checks (single_pass + coupled re-equilibration).
No PBS, no deployment, no default-path change.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
THIS = Path(__file__).resolve().parent
V2 = ROOT / "results/validation/cross_benchmark_resolution_v2"
for p in (str(ROOT), str(THIS), str(V2)):
    if p not in sys.path:
        sys.path.insert(0, p)

import build_c2_c02_conforming_package as bc2  # noqa: E402
import build_c2_c03_r125_nols_package as b3  # noqa: E402
import build_c2_c04_r125_nols_package as b4  # noqa: E402
import conforming_green_refiner as cgr  # noqa: E402
import isolated_case2_integrated_multicycle_pilot as pilot  # noqa: E402
import offline_ratio_sweep_2_15_125 as r2s  # noqa: E402

PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
OUT = THIS / "PRIORITY5_CASE2_FLAG_AB_REPORT_20261217.json"


def _cavity(base_donor, box, ratio=1.25 ** 3):
    x0, x1, y0, y1 = box
    cav = set()
    for eid, conn in list(base_donor.mesh.quads.items()) + list(base_donor.mesh.tris.items()):
        cx = sum(base_donor.mesh.nodes[n][0] for n in conn) / len(conn)
        cy = sum(base_donor.mesh.nodes[n][1] for n in conn) / len(conn)
        if x0 <= cx <= x1 and y0 <= cy <= y1 and (math.hypot(cx - 0.65, cy - 0.65) - 0.10 >= 0.01):
            cav.add(eid)
    ref = r2s.build_ratio_cavity_mesh(base_donor, cav, ratio=ratio)
    assert ref["conformity"]["conforming_q4_t3"] and ref["conformity"]["hanging_ties"] == 0
    circles = r2s.hsm.detect_circular_hole_boundaries(ref["nodes"], ref["quads"], ref["tris"], slit_y=0.50, slit_a0=0.50)
    hole_ok = True
    for c in circles:
        mr = min((v[0] - c["cx"]) ** 2 + (v[1] - c["cy"]) ** 2 for v in ref["nodes"].values()) ** 0.5
        hole_ok = hole_ok and mr >= c["r"] - 1.0e-7
    assert hole_ok
    return ref


def _ab_case(label, donor, base_donor, box):
    ref = _cavity(base_donor, box)
    tr_A, m_A = cgr.transfer_donor_state_to_conforming_mesh(donor, ref)
    tr_B, m_B = cgr.transfer_donor_state_to_conforming_mesh(donor, ref, energy_consistent_h_projection=True)
    chk_A = bc2.run_offline_checks(donor, tr_A)
    chk_B = bc2.run_offline_checks(donor, tr_B)
    info = (m_B.get("energy_consistent_h_projection_info") or {})
    print(f"=== {label} ===")
    print("OFF:", json.dumps({k: chk_A[k] for k in ("single_pass", "coupled")}))
    print("ON :", json.dumps({k: chk_B[k] for k in ("single_pass", "coupled")}))
    print("INFO:", json.dumps(info))
    return {
        "label": label,
        "elems": len(ref["quads"]) + len(ref["tris"]),
        "n_quads": len(ref["quads"]),
        "n_tris": len(ref["tris"]),
        "flag_off": chk_A,
        "flag_on": chk_B,
        "energy_consistent_h_projection_info": info,
    }


def main() -> int:
    base_donor, _ = pilot.load_causal_1429595_inc190(
        pilot.C2_V4_SOLVE_DIR / "PK_C2_C00_EXP5R2_DONOR_V4.inp", pilot.EV_1429595_DIR
    )
    d_c03, _ = b4.load_1429901_terminal()   # C03 terminal (u2=0.006100, max_d=0.5422)
    d_c02, _ = b3.load_1429895_terminal()   # C02 terminal (u2=0.005800, max_d=0.4152)
    r1 = _ab_case("Case2 C03 terminal (1429901) -> C04 receiver mesh (box 0.50-0.61, 0.45-0.565)",
                  d_c03, base_donor, (0.50, 0.61, 0.45, 0.565))
    r2 = _ab_case("Case2 C02 terminal (1429895) -> C03 receiver mesh (box 0.50-0.60, 0.45-0.565)",
                  d_c02, base_donor, (0.50, 0.60, 0.45, 0.565))
    out = {
        "schema": "METHOD_C_PRIORITY5_CASE2_FLAG_AB_V1",
        "date": "2026-12-17",
        "flag": "energy_consistent_h_projection (conforming_green_refiner.transfer_donor_state_to_conforming_mesh)",
        "default_unchanged_when_flag_false": True,
        "cases": [r1, r2],
    }
    OUT.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print("WROTE:", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
