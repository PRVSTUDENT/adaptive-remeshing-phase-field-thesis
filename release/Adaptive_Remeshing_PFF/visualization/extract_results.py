#!/usr/bin/env python3
"""extract_results.py: Portable extraction of authentic solver CSV/JSON/NPZ outputs into normalized datasets."""
import csv
import json
import os
import numpy as np


def load_case_reference_bundle(case_dir):
    """Load authentic load-displacement, cost, energy, and field datasets from a benchmark reference directory."""
    out = {"case_dir": case_dir, "cost": None, "curves": {}, "energy": None, "fields_npz": None, "missing": []}
    for fn in os.listdir(os.path.join(case_dir, "computational_cost")) if os.path.isdir(os.path.join(case_dir, "computational_cost")) else []:
        if fn.endswith(".json"):
            with open(os.path.join(case_dir, "computational_cost", fn), "r", encoding="utf-8") as fh:
                out["cost"] = json.load(fh)
            break
    raw_dir = os.path.join(case_dir, "raw_data")
    if os.path.isdir(raw_dir):
        for fn in sorted(os.listdir(raw_dir)):
            fp = os.path.join(raw_dir, fn)
            if fn.endswith(".json"):
                with open(fp, "r", encoding="utf-8") as fh:
                    out["curves"][fn] = json.load(fh)
            elif fn.endswith(".npz"):
                out["fields_npz"] = fp
    eng_dir = os.path.join(case_dir, "energy_balance")
    if os.path.isdir(eng_dir):
        for fn in sorted(os.listdir(eng_dir)):
            if fn.endswith(".csv"):
                rows = []
                with open(os.path.join(eng_dir, fn), "r", encoding="utf-8") as fh:
                    for r in csv.DictReader(fh):
                        rows.append({k.strip(): v.strip() for k, v in r.items() if k})
                out["energy"] = {"file": fn, "rows": rows}
                break
    if out["energy"] is None:
        out["missing"].append("energy_balance CSV not present in packaged reference_results")
    return out
