import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))
hist = json.load(open(os.path.join(BASE, "data", "rp_history_all_cycles.json")))
out = open(os.path.join(HERE, "diag_steps_out.txt"), "w")
for rec in hist:
    if rec["cycle"] in (0, 1, 21, 22):
        out.write("CYCLE %d steps=%s\n" % (rec["cycle"], list(rec["steps"].keys())))
        for sname, sdata in rec["steps"].items():
            frs = sdata["frames"]
            out.write("  %s n=%d first=%s last=%s\n" % (sname, len(frs), frs[0] if frs else None, frs[-1] if frs else None))
out.close()
