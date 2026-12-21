#!/usr/bin/env python3
"""Build the Case 3 band deck through the proven framework builder."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.remeshing.reusable_2d_adaptive_framework import AdaptiveConfig, ProductionDeckBuilder

CASE = ROOT / "models/pandey_kumar_mode1/normal_baseline_20261217"
CFG = ROOT / "configs/remeshing/f1728_case3_notched_plate_pins.json"
PHYS = CASE / "case3_band_riks/PK_NORMAL_R3_CASE3_BAND_PHYS.inp"
UEL = CASE / "f42_mixed_uel_committed_obstacle_exp_v5_r3.for"
OUT = CASE / "case3_band_riks/PK_NORMAL_R3_CASE3_BAND_FRAMEWORK.inp"

data = json.loads(CFG.read_text(encoding="utf-8"))
data["loading"]["step1_precritical_u2"] = 0.045
data["loading"]["step2_fracture_u2"] = 0.345606
data["deck_options"]["uel_subroutine"] = str(UEL)
data["deck_options"]["frozen_uel_sha256"] = "0F8649330769C1BE515F52684CDD27E36EA668CB244DAB68810298C7ABB24E4A"
cfg = AdaptiveConfig(data)
res = ProductionDeckBuilder.build_deck(str(PHYS), str(OUT), "PK_NORM_R3_CASE3_BAND_FW", cfg,
                                       step1_only=False, uel_source_path=str(UEL))
print(json.dumps(res, indent=2))
