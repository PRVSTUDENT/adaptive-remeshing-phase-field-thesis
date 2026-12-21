#!/usr/bin/env python3
import json
from pathlib import Path
BASE = Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1\autonomous_driver_configs")
LATE_SNAP = {
    "snap_exception": {"enabled": True, "rf2_below_pct_of_peak": 40.0,
                       "require_healing_zero": True, "max_abs_e_fr_hold_jump_pct": 10.0,
                       "require_falling_rf2": True, "disclose": True},
}
def load(name):
    return json.loads((BASE / name).read_text(encoding="utf-8-sig"))
def save(name, obj):
    (BASE / name).write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")

# C4 V21 frozen
j = load("case4_v13.json")
j["title"] = "Pandey-Kumar crossbench Case 4 (Seven-Hole) conforming loop (V13 / AUTODRV V21 frozen v2.3.0 family: late-stage smaller advance/stronger settle + documented snap exception)"
j["upgrade_note"] = ("AUTODRV C4 V21 frozen v2.3.0 family: same driver v2.3.0 and policy as C1 V21 severance run; "
    "base params unchanged (u2_advance=0.0001, 80 incs, settle 0.40, 12-decimal u2, plain donor d + d_lb floor + H interpolation cap, healing early-stop); "
    "late_stage below 50% peak: u2_advance=0.00005, 100 incs, settle 0.45; snap_exception opt-in same criteria "
    "(hold-jump-only, hold-end and end RF2 <40% peak, healing0, |E_FR jump|<=10%, falling RF, disclosed). Frozen UEL/gates otherwise unchanged.")
j["cycle"]["late_stage"] = {"enabled": True, "rf2_below_pct_of_peak": 50.0, "u2_advance_mm": 0.00005,
                            "step2_settle_frac": 0.45, "step2_num_increments": 100}
j["cycle"].update(LATE_SNAP)
save("case4_v13.json", j)

# C2 V21 frozen
j = load("case2_v6.json")
j["title"] = "Pandey & Kumar (2025) Sec 4.4 Plate with an Off-Axis Hole (V6 / AUTODRV V21 frozen v2.3.0 family: late-stage smaller advance/stronger settle + documented snap exception)"
j["cycle"]["step2_num_increments"] = 80
j["cycle"]["step2_settle_frac"] = 0.40
j["cycle"]["step2_ramp"] = "cosine"
j["cycle"]["late_stage"] = {"enabled": True, "rf2_below_pct_of_peak": 50.0, "u2_advance_mm": 0.00015,
                            "step2_settle_frac": 0.45, "step2_num_increments": 100}
j["cycle"].update(LATE_SNAP)
j["v6_change_note"] = ("Frozen v2.3.0 family rerun after C1 V21 single-job severance: retains Case 2 base u2_advance_mm=0.0003 and max_cycles=40; "
    "aligns cycle protocol to frozen family (80 Step-2 incs, settle_frac=0.40, cosine ramp, 12-decimal u2); "
    "late_stage below 50% peak: u2_advance=0.00015, 100 incs, settle 0.45; snap_exception opt-in same criteria as C1 V21 "
    "(hold-jump-only, hold/end RF2<40% peak, healing0, |E_FR|<=10%, falling RF, disclosed). Frozen UEL/gates otherwise unchanged.")
save("case2_v6.json", j)

# C3 V21 frozen prepared
j = load("case3_v6.json")
j["title"] = "Pandey & Kumar (2025) Sec 4.3 Rectangular Notched Plate with Hole and Pin-Hole Pull BCs (V6 MQ64 / AUTODRV V21 frozen v2.3.0 family: late-stage smaller advance/stronger settle + documented snap exception)"
j["cycle"]["late_stage"] = {"enabled": True, "rf2_below_pct_of_peak": 50.0, "u2_advance_mm": 0.003125,
                            "step2_settle_frac": 0.48, "step2_num_increments": 120}
j["cycle"].update(LATE_SNAP)
j["upgrade_note"] = ("AUTODRV C3 V6 MQ64 (frozen v2.3.0 family, prepared pending obsolete V8 1430711 replacement): "
    "retains base u2_advance=0.00625, 100 incs, settle 0.45, 64GB/36h, max level 4/iter 5; "
    "late_stage below 50% peak: u2_advance=0.003125, 120 incs, settle 0.48; snap_exception opt-in same criteria as C1 V21 "
    "(hold-jump-only, hold/end RF2<40% peak, healing0, |E_FR|<=10%, falling RF, disclosed). Frozen UEL/gates otherwise unchanged.")
save("case3_v6.json", j)
print("CONFIGS_OK")
