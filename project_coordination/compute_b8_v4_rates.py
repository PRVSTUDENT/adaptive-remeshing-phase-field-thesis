import csv
import json

PEAK = 4.820729
# load curves (u2, rf2, step, increment)
def load(path):
    rows = []
    for r in list(csv.reader(open(path)))[1:]:
        rows.append((float(r[0]), float(r[1]), int(r[2]), int(r[3])))
    return rows

c3 = load(r"project_coordination/logs/b8_v3_curve.csv")
c4 = load(r"project_coordination/logs/b8_v4_curve.csv")
last3 = c3[-1]
last4 = c4[-1]
inc800 = [r for r in c4 if r[3] == 800 and r[2] == 2][0]
print("v3 live", last3)
print("v4 live", last4)
print("inc800", inc800)

TARGET_U2 = 0.045 + 0.300606  # Step-2 target 0.345606 mm, step time 1.0; u2=0.045+step_time*0.300606
SCALE = TARGET_U2 - 0.045
def steptime(u2):
    return (u2 - 0.045) / SCALE

t800 = (0.736156582832)  # from ODB frame
t3 = steptime(last3[0])
t4 = steptime(last4[0])
wall_h = (33 * 3600 + 3 * 60 + 27 - (31 * 3600 + 53 * 60 + 57)) / 3600.0
dinc_window = last4[3] - last3[3]
du_window = last4[0] - last3[0]
dt_window = t4 - t3
drf_window = last4[1] - last3[1]
inc_per_h = dinc_window / wall_h
st_per_h = dt_window / wall_h
u_per_h = du_window / wall_h
rf_per_h = drf_window / wall_h
remaining_st = 1.0 - t4
eta_step_h = remaining_st / st_per_h
rf_target = 0.05 * PEAK
rf_drop_needed = last4[1] - rf_target
eta_rf_h = rf_drop_needed / (-rf_per_h) if rf_per_h < 0 else float("inf")

out = {
    "odbc800": {"inc": 800, "step_time": t800, "u2": inc800[0], "rf2": inc800[1], "pct_peak": 100 * inc800[1] / PEAK},
    "live_v4": {"inc": last4[3], "step_time": t4, "u2": last4[0], "rf2": last4[1], "pct_peak": 100 * last4[1] / PEAK},
    "live_v3": {"inc": last3[3], "step_time": t3, "u2": last3[0], "rf2": last3[1], "pct_peak": 100 * last3[1] / PEAK},
    "wall_h_between_snapshots": wall_h,
    "delta_since_inc800": {"inc": last4[3] - 800, "step_time": t4 - t800, "u2_mm": last4[0] - inc800[0], "rf2_kn": last4[1] - inc800[1], "rf2_pct_peak": 100 * last4[1] / PEAK - 100 * inc800[1] / PEAK},
    "rates_measured_window_inc803_to_833": {
        "window_inc": dinc_window, "window_hours": wall_h,
        "increments_per_hour": inc_per_h, "step_time_per_hour": st_per_h, "u2_mm_per_hour": u_per_h, "rf2_kn_per_hour": rf_per_h
    },
    "estimates": {
        "remaining_step_time": remaining_st,
        "hours_to_step_end_current_rate": eta_step_h,
        "peak_5pct_target_rf2_kn": rf_target,
        "rf2_drop_needed_kn": rf_drop_needed,
        "hours_to_5pct_at_current_rf2_slope": eta_rf_h,
        "assumptions": "linear extrapolation of the measured inc803-833 window (1.1583 h wall); assumes dt stays at ~0.001 and damage/softening rate unchanged; crack acceleration or arrest would invalidate it"
    },
    "severed": last4[1] <= rf_target,
}
open(r"project_coordination/logs/b8_v4_comparison_rates.json", "w").write(json.dumps(out, indent=2) + "\n")
print(json.dumps(out, indent=1))
