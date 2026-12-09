#!/usr/bin/env python3
"""extract_results.py: Strict chronological dataset loader and frame-manifest parser."""
import csv
import json
import os


def load_case_reference_bundle(case_dir):
    out = {
        "case_dir": case_dir,
        "cost": None,
        "frame_manifest": None,
        "energy_files": [],
        "load_displacement_files": [],
        "raw_files": [],
        "missing": [],
    }
    cost_dir = os.path.join(case_dir, "computational_cost")
    if os.path.isdir(cost_dir):
        for fn in sorted(os.listdir(cost_dir)):
            if fn.endswith(".json"):
                with open(os.path.join(cost_dir, fn), "r", encoding="utf-8") as fh:
                    out["cost"] = json.load(fh)
                break
    fm_path = os.path.join(case_dir, "raw_data", "frame_manifest.json")
    if os.path.isfile(fm_path):
        with open(fm_path, "r", encoding="utf-8") as fh:
            out["frame_manifest"] = json.load(fh)
    else:
        out["missing"].append("raw_data/frame_manifest.json not present")

    eng_dir = os.path.join(case_dir, "energy_balance")
    if os.path.isdir(eng_dir):
        for fn in sorted(os.listdir(eng_dir)):
            if fn.endswith(".csv"):
                rows = []
                with open(os.path.join(eng_dir, fn), "r", encoding="utf-8") as fh:
                    for r in csv.DictReader(fh):
                        rows.append({k.strip(): v.strip() for k, v in r.items() if k})
                out["energy_files"].append({"file": fn, "path": os.path.join(eng_dir, fn), "rows": rows})
    curve_dir = os.path.join(case_dir, "load_displacement")
    if os.path.isdir(curve_dir):
        for fn in sorted(os.listdir(curve_dir)):
            if fn.endswith(".csv"):
                with open(os.path.join(curve_dir, fn), "r", encoding="utf-8", newline="") as fh:
                    rows = list(csv.DictReader(fh))
                out["load_displacement_files"].append({"file": fn, "rows": rows})
    # Some authentic chronological energy audits already carry both measured columns.
    for ef in out["energy_files"]:
        if ef["rows"] and {"u2_rp_mm", "rf2_rp_kN"}.issubset(ef["rows"][0]):
            out["load_displacement_files"].append({"file": ef["file"], "rows": ef["rows"]})
    if not out["load_displacement_files"]:
        out["missing"].append("load-displacement CSV with u2_rp_mm and rf2_rp_kN not available")
    if not out["energy_files"]:
        out["missing"].append("energy_balance CSV not present in selected source (explicitly preserved as unavailable)")
    return out
