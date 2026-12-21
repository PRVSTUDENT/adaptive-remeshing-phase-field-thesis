#!/usr/bin/env python3
import json, shutil
from pathlib import Path
BASE = Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1\autonomous_driver_configs")
COPIES = [
    ("case1_v13.json", "case1_v14.json", "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_refined_donor_v21/PK_C1_PA_D0R2_V8H05.inp",
     "C1 V21RFD refined-donor rerun", "AUTODRV C1 V21RFD frozen v2.3.0 donor fix: starts from refined donor V8H05 (3367 el; notch-tip band h<=l0/2; peak accuracy donor); first remesh trigger causal max_d~0.30 unchanged; path-ahead guard unchanged; late-stage smaller advance/stronger settle below 50% peak and documented snap exception same criteria as C1 V21 1430814 severance evidence; frozen UEL/gates/params unchanged."),
    ("case2_v6.json", "case2_v7.json", "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_refined_donor_v21/PK_C2_PA_D0_H05_COS.inp",
     "C2 V21RFD refined-donor rerun", "AUTODRV C2 V21RFD frozen v2.3.0 donor fix: starts from refined donor H05_COS (3943 el; notch-tip band h<=l0/2; peak accuracy donor); first remesh trigger causal max_d~0.30 unchanged; path-ahead guard unchanged; late-stage smaller advance/stronger settle below 50% peak and documented snap exception same criteria as C1 V21; frozen UEL/gates/params unchanged."),
    ("case4_v13.json", "case4_v14.json", "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_refined_donor_v21/PK_C4_PA_D0_HOLES2L0.inp",
     "C4 V21RFD refined-donor rerun", "AUTODRV C4 V21RFD frozen v2.3.0 donor fix: starts from refined donor HOLES2L0 (23362 el; all-7-hole annulus band refined h<=0.4*l0, notch/process zone refined; peak accuracy donor); first remesh trigger causal max_d~0.30 unchanged; path-ahead guard unchanged; late-stage smaller advance/stronger settle below 50% peak and documented snap exception same criteria as C1 V21; frozen UEL/gates/params unchanged."),
]
for src, dst, deck_rel, title, note in COPIES:
    j = json.loads((BASE / src).read_text(encoding="utf-8-sig"))
    j["title"] = title
    j["upgrade_note"] = note
    j["coarse_donor"]["deck_rel"] = deck_rel
    (BASE / dst).write_text(json.dumps(j, indent=2) + "\n", encoding="utf-8")
    print("WROTE", dst, deck_rel)
