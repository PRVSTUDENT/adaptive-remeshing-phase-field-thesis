# -*- coding: utf-8 -*-
"""Abaqus Python 2/3 read-only ODB SDV1 irreversibility audit across sampled F1640 outer ODBs."""
from __future__ import print_function
import json
import os
import sys


def main():
    if len(sys.argv) < 3:
        raise SystemExit("Usage: abaqus python audit_f1640_odb_sdv1.py <eq_dir> <out_json>")
    eq_dir = sys.argv[1]
    out_json = sys.argv[2]
    from odbAccess import openOdb

    sampled_outers = [1, 10, 50, 100, 140]
    per_outer = {}
    prev_map = None
    prev_k = None
    pairwise = []
    global_min_diff = 1.0e99
    total_drops_1e6 = 0
    ip_count = None

    for k in sampled_outers:
        odb_path = os.path.join(
            eq_dir,
            "step_01_outer_%02d_phase" % k,
            "M1_C6_CP02_R1_PHASE_O%02d.odb" % k,
        )
        odb = openOdb(path=odb_path, readOnly=True)
        try:
            step_name = list(odb.steps.keys())[0]
            frame = odb.steps[step_name].frames[-1]
            has_sdv1 = "SDV1" in frame.fieldOutputs
            has_sdv14 = "SDV14" in frame.fieldOutputs
            field_key = "SDV1" if has_sdv1 else ("SDV14" if has_sdv14 else None)
            if field_key is None:
                raise RuntimeError("Neither SDV1 nor SDV14 in ODB %s (keys=%s)" % (odb_path, str(list(frame.fieldOutputs.keys()))))
            vals = {}
            for v in frame.fieldOutputs[field_key].values:
                vals[(int(v.elementLabel), int(v.integrationPoint))] = float(v.data)
            ip_count = len(vals)
            vlist = list(vals.values())
            per_outer[str(k)] = {
                "field_key": field_key,
                "ip_count": ip_count,
                "min": min(vlist),
                "max": max(vlist),
            }
            if prev_map is not None:
                diffs = [vals[idx] - prev_map[idx] for idx in prev_map]
                md = min(diffs)
                drops = sum(1 for d in diffs if d < -1.0e-6)
                global_min_diff = min(global_min_diff, md)
                total_drops_1e6 += drops
                pairwise.append({
                    "from_outer": prev_k,
                    "to_outer": k,
                    "min_diff": md,
                    "max_diff": max(diffs),
                    "drops_lt_minus_1e6": drops,
                })
            prev_map = vals
            prev_k = k
        finally:
            odb.close()

    res = {
        "schema": 1,
        "sampled_outers": sampled_outers,
        "ip_count_per_odb": ip_count,
        "per_outer": per_outer,
        "pairwise": pairwise,
        "global_min_pairwise_sdv1_diff": global_min_diff,
        "total_ip_drops_gt_1e6": total_drops_1e6,
        "outer_1_sdv1_max": per_outer["1"]["max"],
        "outer_140_sdv1_max": per_outer["140"]["max"],
    }
    with open(out_json, "w") as fh:
        json.dump(res, fh, indent=2, sort_keys=True)
    print("ODB_SDV1_AUDIT_OK: ip_count=%d global_min_diff=%.3e drops=%d" % (ip_count, global_min_diff, total_drops_1e6))


if __name__ == "__main__":
    main()
