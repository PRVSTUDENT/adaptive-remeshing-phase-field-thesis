import json
from pathlib import Path
V1 = Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
src = V1 / "autonomous_driver_configs" / "case3_v7.json"
dst = V1 / "autonomous_driver_configs" / "case3_v8.json"
c = json.loads(src.read_text(encoding="utf-8"))
c["coarse_donor"]["deck_rel"] = "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P3_case3_broad_refined_donor_v21/PK_C3_BROAD_RFD_D0.inp"
c["coarse_donor"]["causal_cutoff"]["expected_from_recorded"] = {
    "note": "Broad damage/tip-derived C3 donor from post-snap accepted cycle4 snapshot of 1431023 (d>=0.5 band 6*l0; no predefined path coordinates); cutoff max_d_threshold=0.30.",
    "source": "build_c3_broad_refined_donor_20261222.py; snapshot sha F0CE3B1E...296A3F",
}
c["upgrade_note"] = (str(c.get("upgrade_note", "")) + " | V21RFD3: broad damage/tip-derived refined donor (13,655 el; h<=l0/2 band 6*l0, max h/l0 0.4971; 3/3 holes untouched) to prevent cycle5 corridor-expansion hold jump.").strip()
dst.write_text(json.dumps(c, indent=2) + "\n", encoding="utf-8")
print(dst)
