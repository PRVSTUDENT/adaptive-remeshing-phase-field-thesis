"""Offline plateau diagnosis from _r10i trace. Read-only. Model muse-ember-1.1 free."""
import json, collections
import numpy as np

P = r"D:\Master thesis\methodc-local-97f8c363f\results\validation\stagec_20261212_053_r10i\increment16_1427568_consistent_coupled_newton_r3.json"
d = json.load(open(P, encoding="utf-8"))
st = d["experimental_tolerance_continuation"]["load_states"][1]
tr = st.get("correction_trace", []) or []
print("trace:", len(tr), "term:", st.get("termination_mechanism"))
alphas, att, fb, pd_applied, slopes = [], [], [], [], []
for e in tr:
    if not isinstance(e, dict):
        continue
    a = e.get("alpha")
    alphas.append(a if isinstance(a, (int, float)) else None)
    att.append(e.get("attempted_candidates"))
    td = e.get("tr_diag") or {}
    sg = td.get("descent_safeguard") or {}
    fb.append(1 if sg.get("returned_direction_source") == "CAUCHY_FALLBACK" else 0)
    pd_applied.append(1 if (td.get("pdas_direction") or {}).get("applied") else 0)
    slopes.append(e.get("directional_slope"))
al = [x for x in alphas if isinstance(x, (int, float)) and x > 0]
print("alpha: min", min(al) if al else None, "median", float(np.median(al)) if al else None, "max", max(al) if al else None, "n_full(==1)", sum(1 for x in al if x == 1.0))
print("attempted_candidates: min", min(x for x in att if isinstance(x, int)), "max", max(x for x in att if isinstance(x, int)), "mean", sum(x for x in att if isinstance(x, int)) / max(1, len([x for x in att if isinstance(x, int)])))
print("fallback:", sum(fb), "pdas_applied:", sum(pd_applied))
comb = [e["residuals_before"]["combined_inf"] for e in tr if isinstance(e, dict) and isinstance(e.get("residuals_before"), dict)]
print("combined[0,25,50,75,99]:", [comb[i] for i in (0, 25, 50, 75, 99) if i < len(comb)])
print("last20 combined mean ratio:", (sum(comb[-20:]) / 20) / comb[0] if comb else None)
