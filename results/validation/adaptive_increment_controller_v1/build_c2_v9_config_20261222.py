import json
from pathlib import Path
V1 = Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
src = V1 / "autonomous_driver_configs" / "case2_v8.json"
dst = V1 / "autonomous_driver_configs" / "case2_v9.json"
c = json.loads(src.read_text(encoding="utf-8"))
r = c["cycle"]["refinement"]
old_h = json.dumps(r, sort_keys=True)
r["strategy"] = "red_green_current"
r["red_green"] = {
    "allowed_max_level": 3, "max_refinement_iterations": 3,
    "zz_top_frac": 0.02, "zz_top_count": 150, "min_elem_area_mm2": 1e-05,
    "max_elem_d_elem": 0.6, "apply_arc_snapback": True, "flank_aware": True,
    "enforce_donor_h_le_l0_half": True,
    "corridor": {
        "include_damage_wake": True, "damage_node_threshold": 0.15,
        "tip_ahead_mm": 0.085, "wake_back_mm": 0.002, "half_height_mm": 0.05,
        "corridor_x_min_mm": 0.5, "corridor_x_max_mm": 0.635,
        "corridor_y_min_mm": 0.45, "corridor_y_max_mm": 0.6,
        "hole_clearance_mm": 0.01,
        "notes": "Ratio-cavity sliver fix: reuse shared conforming red-green receiver strategy with same causal tip/wake corridor and hole clearance; avoids ratio_cavity ear-clip sliver T3 (min area 1.94e-9) that caused Step-1 phase-DOF nonconvergence at cycle1."
    },
    "notes": "C2 V21RFDB_R2: shared red_green_current strategy (as C1/C3/C4), slit/hole-safe conforming green closure with repair; h<=l0/2 band enforced."
}
c["v9_change_note"] = "22 Dec 2026: ratio_cavity_base receiver produced min T3 area 1.939e-9 / nonconvergent Step-1 hold at cycle1 (1431050 R1). Switch C2 cycle refinement to shared red_green_current with identical causal corridor/hole clearance; all V21 physics/gates/advance/snap criteria unchanged."
dst.write_text(json.dumps(c, indent=2) + "\n", encoding="utf-8")
print(dst)
