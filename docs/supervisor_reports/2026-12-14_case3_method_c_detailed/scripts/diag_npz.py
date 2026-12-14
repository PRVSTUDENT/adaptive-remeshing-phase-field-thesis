import os
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))
out = open(os.path.join(HERE, "diag_out.txt"), "w")
for c in (0, 21, 22):
    p = os.path.join(BASE, "data", "cycle%02d_audit.npz" % c)
    z = np.load(p, allow_pickle=False)
    out.write("CYCLE %d keys=%d\n" % (c, len(z.files)))
    for k in sorted(z.files):
        try:
            out.write("  %s shape=%s dtype=%s\n" % (k, z[k].shape, z[k].dtype))
        except Exception as e:
            out.write("  %s ERROR %s\n" % (k, e))
out.close()
print("diag done")
