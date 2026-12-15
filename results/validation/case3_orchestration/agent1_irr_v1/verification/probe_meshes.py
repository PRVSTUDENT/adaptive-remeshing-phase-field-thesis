# -*- coding: utf-8 -*-
import sys, os
import numpy as np

REPO = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07", "verification"))
sys.path.insert(0, os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07_v5", "verification"))
import c07_current_transfer_and_hold_audit as prev
import c07_v5_transfer_core as core

PREP = os.path.join(REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")
for nm, f in [("C06", "PK_METHOD_C_CASE3_CYCLE6.inp"), ("C07", "PK_METHOD_C_CASE3_CYCLE7.inp")]:
    m = prev.parse_layered_deck_mesh(os.path.join(PREP, f))
    print(nm, "nodes", len(m["nodes"]), "quads", len(m["quads"]), "tris", len(m["tris"]))
    nids = sorted(m["nodes"])
    X = np.array([m["nodes"][n][0] for n in nids]); Y = np.array([m["nodes"][n][1] for n in nids])
    print("   x", X.min(), X.max(), "y", Y.min(), Y.max(), "unique x", len(np.unique(np.round(X, 9))), "unique y", len(np.unique(np.round(Y, 9))))
    nrect = 0; npar = 0; tot = 0
    for e, c in m["quads"].items():
        co = np.array([m["nodes"][k] for k in c]); tot += 1
        x = co[:, 0]; y = co[:, 1]
        if len(set(np.round(x, 9))) == 2 and len(set(np.round(y, 9))) == 2:
            nrect += 1
        sc = max(1.0, np.abs(co).max())
        if (np.abs((co[1] - co[0]) - (co[2] - co[3])).max() < 1e-9 * sc
                and np.abs((co[3] - co[0]) - (co[2] - co[1])).max() < 1e-9 * sc):
            npar += 1
    print("   quads", tot, "axis_rect", nrect, "parallelogram", npar)
    # element areas
    qa = [core.polygon_area(np.array([m["nodes"][k] for k in c])) for c in m["quads"].values()]
    ta = [core.polygon_area(np.array([m["nodes"][k] for k in c])) for c in m["tris"].values()]
    print("   area total", sum(qa) + sum(ta), "qmin", min(qa) if qa else None, "qmax", max(qa) if qa else None)
