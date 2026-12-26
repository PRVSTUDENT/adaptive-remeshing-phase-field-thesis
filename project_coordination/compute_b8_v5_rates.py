import csv
import json

PEAK = 4.820729
SCALE = 0.345606 - 0.045

def load(path):
    return [(float(r[0]), float(r[1]), int(r[2]), int(r[3])) for r in list(csv.reader(open(path)))[1:]]

c4 = load(r"project_coordination/logs/b8_v4_curve.csv")
c5 = load(r"project_coordination/logs/b8_v5_curve.csv")
last4 = c4[-1]
last5 = c5[-1]
inc800 = [r for r in c5 if r[3] == 800 and r[2] == 2][0]
inc900 = [r for r in c5 if r[3] == 900 and r[2] == 2][0]
t800 = 0.736156582832
t900 = (inc900[0] - 0.045) / SCALE
t4 = (last4[0] - 0.045) / SCALE
t5 = (last5[0] - 0.045) / SCALE
wall_v4 = 33 * 3600 + 3 * 60 + 27
wall_v5 = 41 * 3600 + 20 * 60 + 52
wall_h = (wall_v5 - wall_v4) / 3600.0
dinc = last5[3] - last4[3]
du = last5[0] - last4[0]
dt = t5 - t4
drf = last5[1] - last4[1]
inc_h = dinc / wall_h
st_h = dt / wall_h
u_h = du / wall_h
rf_h = drf / wall_h
remaining_st = 1.0 - t5
eta_step = remaining_st / st_h
target = 0.05 * PEAK
drop = last5[1] - target
eta_rf = drop / (-rf_h)
out = {
    "odbc800": {"inc": 800, "step_time": t800, "u2": inc800[0], "rf2": inc800[1], "pct": 100 * inc800[1] / PEAK},
    "odbc900": {"inc": 900, "step_time": t900, "u2": inc900[0], "rf2": inc900[1], "pct": 100 * inc900[1] / PEAK},
    "live_v4_inc833": {"inc": last4[3], "step_time": t4, "u2": last4[0], "rf2": last4[1], "pct": 100 * last4[1] / PEAK},
    "live_v5": {"inc": last5[3], "step_time": t5, "u2": last5[0], "rf2": last5[1], "pct": 100 * last5[1] / PEAK},
    "peak_so_far": {"inc": 85, "u2": 0.07055151, "rf2": PEAK, "pct": 100.0},
    "delta_inc800_to_900": {"inc": 100, "step_time": t900 - t800, "u2": inc900[0] - inc800[0], "rf2": inc900[1] - inc800[1]},
    "delta_inc800_to_live996": {"inc": last5[3] - 800, "step_time": t5 - t800, "u2": last5[0] - inc800[0], "rf2": last5[1] - inc800[1]},
    "delta_inc833_to_live996": {"inc": dinc, "wall_h": wall_h, "step_time": dt, "u2": du, "rf2": drf, "pct_peak": 100 * last5[1] / PEAK - 100 * last4[1] / PEAK},
    "rates": {"increments_per_hour": inc_h, "step_time_per_hour": st_h, "u2_mm_per_hour": u_h, "rf2_kn_per_hour": rf_h},
    "estimates": {"remaining_step_time": remaining_st, "hours_to_step_end_at_rate": eta_step, "target_5pct_rf2_kn": target, "rf2_drop_needed_kn": drop, "hours_to_5pct_at_rate": eta_rf, "assumptions": "linear extrapolation of measured inc833->996 window (8.290 h wall), constant dt=0.001 and unchanged softening slope; crack acceleration changes ETA"},
}
open(r"project_coordination/logs/b8_v5_rates.json", "w").write(json.dumps(out, indent=2) + "\n")
print(json.dumps(out, indent=1))
