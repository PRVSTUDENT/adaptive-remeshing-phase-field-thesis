# -*- coding: utf-8 -*-
"""Timing probe: certify the first N pairs of the fixed-receiver baseline case."""
import json, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import irr_common as C
import irr_certify as IC
import irr_t10_compare as T10

N = int(sys.argv[1]) if len(sys.argv) > 1 else 2000
which = sys.argv[2] if len(sys.argv) > 2 else "A2_fixed_receiver_unconstrained"
limits = IC.ensure_limits()
cases = T10.case_definitions()
cd = [c for c in cases if c["id"] == which][0]
t0 = time.time()
s, w, pd = IC.certify_case(cd["receiver_mesh"], cd["d_rec"], cd["donor_mesh"], cd["d_don"],
                           limits, which, verbose=True, max_pairs=N)
print(json.dumps(s, indent=1)[:2500])
print("TOTAL", time.time() - t0)
print("leaves dist: max", pd["n_leaves"].max(), "mean", pd["n_leaves"].mean())
print("frac pairs with pass area", (pd["area_pass"] > 0).mean(),
      "fail", (pd["area_fail"] > 0).mean(), "unres", (pd["area_unres"] > 0).mean())
