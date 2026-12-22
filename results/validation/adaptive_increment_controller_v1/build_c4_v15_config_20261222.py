import json
from pathlib import Path
V1 = Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
src = V1 / "autonomous_driver_configs" / "case4_v14.json"
dst = V1 / "autonomous_driver_configs" / "case4_v15.json"
c = json.loads(src.read_text(encoding="utf-8"))
c["solver"]["per_attempt_timeout_sec"] = 28800.0
c["solver"]["inactivity_timeout_sec"] = 7200.0
c["v15_change_note"] = ("22 Dec 2026: 1431019 coarse donor solver reached Step-1 inc651 varying step time 0.873 and was still converging (11 iters/inc, time inc 2e-3) when per_attempt_timeout_sec=14400 s fired -> COARSE_DONOR_SOLVE_FAILED:SOLVER:TIMED_OUT. Raise per_attempt_timeout_sec to 28800 s (8h) within unchanged 11h wall_budget/36h mediumq; all V21 physics/gates/advance/snap criteria/donor unchanged.")
dst.write_text(json.dumps(c, indent=2) + "\n", encoding="utf-8")
print(dst)
