import csv
import json
import re

sta_lines = []
for l in open(r"project_coordination/logs/b8_sta_snapshot.sta", encoding="utf-8", errors="ignore"):
    if re.match(r"^\s*\d", l):
        sta_lines.append(l.split())

inc85 = [r for r in sta_lines if r[0] == "2" and r[1] == "85"]
print("sta inc85", inc85)
print("sta last", sta_lines[-1], "rows", len(sta_lines))

rows = []
for r in list(csv.reader(open(r"project_coordination/logs/b8_peakso_far_rf_u.csv")))[1:]:
    rows.append((float(r[0]), float(r[1]), int(r[2]), int(r[3])))

mx = max(rows, key=lambda x: x[1])
after = [r for r in rows if r[2] == 2 and r[3] > mx[3]]
loc = []
for i in range(1, len(after) - 1):
    if after[i][1] > after[i - 1][1] and after[i][1] > after[i + 1][1]:
        loc.append(after[i])
print("peak", mx)
print("secondary local maxima after peak", len(loc), loc[:5])
last = rows[-1]
print("latest", last, "pct", 100 * last[1] / mx[1])
print("peak vs band6 pct", 100 * (mx[1] - 6.1710592) / 6.1710592)
out = {
    "peak_so_far": {"u2_mm": mx[0], "rf2_kn": mx[1], "step": mx[2], "increment": mx[3], "sta_row": inc85[-1] if inc85 else None},
    "latest_dat": {"u2_mm": last[0], "rf2_kn": last[1], "step": last[2], "increment": last[3], "pct_of_peak_so_far": 100 * last[1] / mx[1]},
    "sta_latest": sta_lines[-1],
    "secondary_peaks_after_main": loc,
    "band6_peak_compare_pct": 100 * (mx[1] - 6.1710592) / 6.1710592,
}
open(r"project_coordination/logs/b8_peakso_far_stats.json", "w").write(json.dumps(out, indent=2) + "\n")
