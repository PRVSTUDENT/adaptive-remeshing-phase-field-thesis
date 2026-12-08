# -*- coding: utf-8 -*-
"""
odb_extract_abq.py (Package 311)
================================
Standalone Abaqus Python ODB extraction script executed via `/app/bin/abq2025 python`.
Extracts chronological step/frame U, RF, SDV, MISESERI, S, and E summaries plus terminal
node-level displacement/reaction and element-level SDV/MISESERI values to JSON & CSV
without relying on external packages inside Abaqus Python.
"""

import csv
import json
import os
import sys

import odbAccess


def _val_scalar(data):
    try:
        return float(data[0])
    except Exception:
        return float(data)


def extract_odb(odb_path, out_dir, prefix):
    """Open Abaqus ODB read-only and extract chronological & terminal summary artifacts."""
    odb = odbAccess.openOdb(odb_path, readOnly=True)
    frame_rows = []
    terminal_snapshot = None

    rp_set = None
    for sname in ("N_RP", "ALLNODES"):
        if sname in odb.rootAssembly.nodeSets:
            rp_set = odb.rootAssembly.nodeSets[sname]
            if sname == "N_RP":
                break

    for step_name in odb.steps.keys():
        step = odb.steps[step_name]
        for idx, frame in enumerate(step.frames):
            fvals = frame.fieldOutputs
            rp_u2 = None
            rp_rf2 = None
            if "U" in fvals and rp_set is not None:
                sub_u = fvals["U"].getSubset(region=rp_set)
                if sub_u.values:
                    rp_u2 = float(sub_u.values[0].data[1])
            if "RF" in fvals and rp_set is not None:
                sub_rf = fvals["RF"].getSubset(region=rp_set)
                if sub_rf.values:
                    rp_rf2 = float(sub_rf.values[0].data[1])

            miseseri_max = None
            miseseri_min = None
            if "MISESERI" in fvals:
                mv = [_val_scalar(v.data) for v in fvals["MISESERI"].values]
                if mv:
                    miseseri_min = float(min(mv))
                    miseseri_max = float(max(mv))

            sdv1_min = None
            sdv1_max = None
            sdv_key = "SDV1" if "SDV1" in fvals else ("SDV_1" if "SDV_1" in fvals else None)
            if sdv_key:
                dv = [_val_scalar(v.data) for v in fvals[sdv_key].values]
                if dv:
                    sdv1_min = float(min(dv))
                    sdv1_max = float(max(dv))

            row = {
                "step_name": str(step_name),
                "frame_index": int(idx),
                "frame_id": int(frame.frameId),
                "frame_value": float(frame.frameValue),
                "rp_u2_mm": rp_u2,
                "rp_rf2_kN": rp_rf2,
                "miseseri_min": miseseri_min,
                "miseseri_max": miseseri_max,
                "sdv1_min": sdv1_min,
                "sdv1_max": sdv1_max,
                "field_keys": sorted(str(k) for k in fvals.keys()),
            }
            frame_rows.append(row)
            terminal_snapshot = (step_name, frame, row)

    out_json = os.path.join(out_dir, "%s_odb_extracted_summary.json" % prefix)
    out_csv = os.path.join(out_dir, "%s_odb_chronological_frames.csv" % prefix)
    out_term_fields = os.path.join(out_dir, "%s_odb_terminal_fields.json" % prefix)

    with open(out_csv, "w") as cf:
        w = csv.writer(cf)
        w.writerow(["step_name", "frame_index", "frame_id", "frame_value", "rp_u2_mm", "rp_rf2_kN", "miseseri_min", "miseseri_max", "sdv1_min", "sdv1_max"])
        for r in frame_rows:
            w.writerow([
                r["step_name"], r["frame_index"], r["frame_id"], r["frame_value"],
                r["rp_u2_mm"], r["rp_rf2_kN"], r["miseseri_min"], r["miseseri_max"],
                r["sdv1_min"], r["sdv1_max"],
            ])

    term_payload = {}
    if terminal_snapshot is not None:
        sname, frame, row = terminal_snapshot
        fvals = frame.fieldOutputs
        term_payload = {
            "step_name": str(sname),
            "frame_id": int(frame.frameId),
            "frame_value": float(frame.frameValue),
            "rp_u2_mm": row["rp_u2_mm"],
            "rp_rf2_kN": row["rp_rf2_kN"],
            "miseseri_by_elem_gp": [
                {"eid": int(v.elementLabel), "gp": int(getattr(v, "integrationPoint", 1)), "val": _val_scalar(v.data)}
                for v in (fvals["MISESERI"].values if "MISESERI" in fvals else [])
            ],
            "nodal_u_last_frame": {
                str(int(v.nodeLabel)): [float(v.data[0]), float(v.data[1])]
                for v in (fvals["U"].values if "U" in fvals else [])
            },
        }
        with open(out_term_fields, "w") as tf:
            json.dump(term_payload, tf)

    summary = {
        "odb_path": os.path.abspath(odb_path),
        "n_steps": len(odb.steps),
        "n_frames_total": len(frame_rows),
        "terminal_frame": frame_rows[-1] if frame_rows else None,
        "odb_chronological_csv": os.path.abspath(out_csv),
        "odb_terminal_fields_json": os.path.abspath(out_term_fields) if term_payload else None,
    }
    with open(out_json, "w") as jf:
        json.dump(summary, jf, indent=2)
    odb.close()
    print(json.dumps(summary, indent=2))


def main():
    if len(sys.argv) < 4:
        sys.stderr.write("Usage: odb_extract_abq.py <odb_path> <out_dir> <prefix>\n")
        sys.exit(2)
    extract_odb(sys.argv[1], sys.argv[2], sys.argv[3])


if __name__ == "__main__":
    main()
