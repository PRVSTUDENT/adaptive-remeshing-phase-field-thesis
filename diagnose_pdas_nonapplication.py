"""Offline read-only diagnosis of PDAS non-application in _r10f forward trace.
Model: muse-ember-1.1 (free). No solver execution; archived JSON only."""
import json, collections

P = r"D:\Master thesis\methodc-local-97f8c363f\results\validation\stagec_20261212_053_r10f\increment16_1427568_consistent_coupled_newton_r3.json"
d = json.load(open(P, encoding="utf-8"))
st = d["experimental_tolerance_continuation"]["load_states"][1]
tr = st.get("correction_trace", []) or []
print("diag_status:", d.get("status"), "| trace:", len(tr), "| term:", st.get("termination_mechanism"))

def classify(e):
    td = e.get("tr_diag") or {}
    pd = td.get("pdas_direction") or {}
    sg = td.get("descent_safeguard") or {}
    src = sg.get("returned_direction_source")
    if not pd.get("enabled"):
        return "PDAS_DISABLED"
    if pd.get("applied"):
        return "APPLIED"
    fail = pd.get("failure", "NOT_COMPUTED_OR_REJECTED_DOWNSTREAM")
    if fail.startswith("PDAS_INCONSISTENT"):
        return "INCONSISTENT"
    if fail.startswith("PDAS_INFEASIBLE"):
        return "INFEASIBLE"
    if fail.startswith("PDAS_CYCLE"):
        return "CYCLE"
    return "PDAS_NOT_APPLIED:" + str(fail) + "|src=" + str(src)

counts = collections.Counter()
first = {}
pdas_seen = []
for i, e in enumerate(tr):
    if not isinstance(e, dict):
        counts["NONDICT_ENTRY"] += 1
        continue
    c = classify(e)
    counts[c] += 1
    first.setdefault(c, i)
    pd = (e.get("tr_diag") or {}).get("pdas_direction") or {}
    if pd:
        pdas_seen.append((i, pd.get("enabled"), pd.get("applied"), pd.get("failure"),
                          pd.get("active_count"), pd.get("corrections"), pd.get("consistent"),
                          pd.get("feasible_trial")))
print("counts:", dict(counts))
print("first_occurrence:", first)
print("pdas_entries_sample(first3+last3):", pdas_seen[:3], pdas_seen[-3:] if len(pdas_seen) > 3 else "")
print("pdas_entries_total:", len(pdas_seen))
# safeguard source cross-check
src_counts = collections.Counter()
for e in tr:
    if isinstance(e, dict):
        src_counts[str(((e.get("tr_diag") or {}).get("descent_safeguard") or {}).get("returned_direction_source"))] += 1
print("safeguard_sources:", dict(src_counts))
