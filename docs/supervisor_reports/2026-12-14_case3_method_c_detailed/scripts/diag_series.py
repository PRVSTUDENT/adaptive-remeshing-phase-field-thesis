import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))
hist = {r["cycle"]: r for r in json.load(open(os.path.join(BASE, "data", "rp_history_all_cycles.json")))}
out = open(os.path.join(HERE, "diag_series_out.txt"), "w")

def series(rec):
    rows = []
    for sname, sdata in rec["steps"].items():
        for fr in sdata["frames"]:
            u, f = fr.get("U_RP"), fr.get("RF_RP")
            if u and f:
                rows.append((sname, fr["i"], float(u[1]), float(f[1])))
    def stepnum(s):
        digits = "".join(ch for ch in s if ch.isdigit())
        return int(digits[0]) if digits else 99
    rows.sort(key=lambda r: (stepnum(r[0]), r[1]))
    return rows

for c in (0, 1):
    s = series(hist[c])
    out.write("CYCLE %d last3=%s\n" % (c, s[-3:]))
out.close()
