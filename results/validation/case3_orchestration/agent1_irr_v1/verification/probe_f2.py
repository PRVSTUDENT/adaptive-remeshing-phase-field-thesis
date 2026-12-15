# -*- coding: utf-8 -*-
import json, os
p = r"results\validation\case3_orchestration\agent1_irr_v1\IRR_T02_MANUFACTURED_ACTIVE_OBSTACLE_FIXTURES.json"
d = json.load(open(p))
print(json.dumps(d["counts"], indent=1))
print(json.dumps(d["obstacle_sensitivity"], indent=1))
for f in d["fixtures"]:
    print("%-46s admiss=%s r5_lowviol=%.3e ratio=%.3e" % (
        f["id"], f["admissibility"]["lower_bound_satisfied"] and f["admissibility"]["upper_bound_satisfied"],
        f["r5_penalty_control"]["lower_bound_violation"], f["r5_penalty_control"]["violation_over_tolerance_ratio"]))
