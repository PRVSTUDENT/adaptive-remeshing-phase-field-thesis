import csv
import re
import sys

dat = sys.argv[1]
outcsv = sys.argv[2]
outjson = sys.argv[3]

lines = open(dat, encoding="utf-8", errors="ignore").read().splitlines()
rows = []
i = 0
while i < len(lines):
    if "NODE FOOT-" in lines[i] and "U2" in lines[i] and "RF2" in lines[i]:
        j = i + 1
        while j < len(lines) and not re.match(r"^\s*999999\s+", lines[j]):
            j += 1
        if j < len(lines):
            parts = lines[j].split()
            rows.append((float(parts[1]), float(parts[2])))
            i = j + 1
            continue
    i += 1

# deduplicate consecutive identical pairs and prepend (0,0)
cleaned = [(0.0, 0.0)]
for u, f in rows:
    if abs(u - cleaned[-1][0]) > 1e-12 or abs(f - cleaned[-1][1]) > 1e-12:
        cleaned.append((u, f))

with open(outcsv, "w", newline="") as fh:
    w = csv.writer(fh)
    w.writerow(["u2_mm", "rf2_kn"])
    for u, f in cleaned:
        w.writerow([u, f])

peak = max(cleaned, key=lambda x: x[1])
term = cleaned[-1]
import json

summary = {
    "printed_increments": len(rows),
    "curve_points": len(cleaned),
    "peak": {"u2_mm": peak[0], "rf2_kn": peak[1]},
    "terminal": {"u2_mm": term[0], "rf2_kn": term[1]},
    "terminal_pct_of_peak": 100.0 * term[1] / peak[1],
    "severed": term[1] <= 0.05 * peak[1],
}
open(outjson, "w").write(json.dumps(summary, indent=2) + "\n")
print(json.dumps(summary, indent=2))
