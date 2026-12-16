# -*- coding: utf-8 -*-
"""Read-only Abaqus Python extractor for authentic Case 4 (five-hole) donor ODB.

Reads models/pandey_kumar_mode1/213_f1720_coarse_coupled/PK_F1720_COARSE_COUPLED.odb
without modifying any ODB, and exports a lightweight JSON donor state for
offline Level 1 / Level 2 cross-benchmark regression testing.
"""
from __future__ import print_function
import json
import os

import odbAccess


def main():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    odb_path = os.path.join(
        repo_root, "models", "pandey_kumar_mode1", "213_f1720_coarse_coupled",
        "PK_F1720_COARSE_COUPLED.odb"
    )
    out_path = os.path.join(
        os.path.dirname(__file__), "case4_f1720_coarse_donor_frame178.json"
    )
    n_phys = 2747
    offset = 2 * n_phys  # 5494

    odb = odbAccess.openOdb(path=odb_path, readOnly=True)
    try:
        step = odb.steps["Step-2"]
        n_frames = len(step.frames)
        f_last = step.frames[-1]
        f_prev = step.frames[-2]

        def extract_frame_data(frame):
            fo = frame.fieldOutputs
            u_vals = fo["U"].values
            rf_vals = fo["RF"].values
            sdv1_vals = fo["SDV1"].values
            sdv2_vals = fo["SDV2"].values
            miseseri_vals = fo["MISESERI"].values

            u_nodal = {}
            for v in u_vals:
                lbl = int(v.nodeLabel)
                u_nodal[str(lbl)] = [float(v.data[0]), float(v.data[1])]

            rp_u2 = u_nodal.get("2845", [None, None])[1]
            rp_rf2 = None
            bot_rf2_sum = 0.0
            for v in rf_vals:
                lbl = int(v.nodeLabel)
                if lbl == 2845:
                    rp_rf2 = float(v.data[1])
                else:
                    bot_rf2_sum += float(v.data[1])

            gp_d = {}
            gp_h = {}
            gp_miseseri = {}
            for v in sdv1_vals:
                phys_eid = int(v.elementLabel) - offset
                ip = int(getattr(v, "integrationPoint", 1) or 1)
                gp_d["%d_%d" % (phys_eid, ip)] = float(v.data)
            for v in sdv2_vals:
                phys_eid = int(v.elementLabel) - offset
                ip = int(getattr(v, "integrationPoint", 1) or 1)
                gp_h["%d_%d" % (phys_eid, ip)] = float(v.data)
            for v in miseseri_vals:
                phys_eid = int(v.elementLabel) - offset
                ip = int(getattr(v, "integrationPoint", 1) or 1)
                gp_miseseri["%d_%d" % (phys_eid, ip)] = float(v.data)

            return {
                "frame_value": float(frame.frameValue),
                "increment_number": int(getattr(frame, "incrementNumber", -1)),
                "u_nodal": u_nodal,
                "rp_u2": rp_u2,
                "rp_rf2": rp_rf2,
                "rf_bottom_sum_y": float(bot_rf2_sum),
                "gp_d": gp_d,
                "gp_h": gp_h,
                "gp_miseseri": gp_miseseri,
            }

        last_data = extract_frame_data(f_last)
        prev_data = extract_frame_data(f_prev)

        # Compute temporal GP delta across all adjacent Step-2 frames (sampled at frequency=2)
        min_dd = 1e9
        min_dd_key = None
        violations = 0
        for k, d_now in last_data["gp_d"].items():
            d_old = prev_data["gp_d"].get(k, 0.0)
            dd = d_now - d_old
            if dd < min_dd:
                min_dd = dd
                min_dd_key = k
            if dd < -1.0e-7:
                violations += 1

        d_vals = list(last_data["gp_d"].values())
        h_vals = list(last_data["gp_h"].values())
        payload = {
            "record": "CASE4_FIVE_HOLE_F1720_AUTHENTIC_ODB_DONOR_V1",
            "odb_path": "models/pandey_kumar_mode1/213_f1720_coarse_coupled/PK_F1720_COARSE_COUPLED.odb",
            "step": "Step-2",
            "n_frames_step2": n_frames,
            "last_frame_idx": n_frames - 1,
            "prev_frame_idx": n_frames - 2,
            "frame_value": last_data["frame_value"],
            "increment_number": last_data["increment_number"],
            "terminal_u2_mm": last_data["rp_u2"],
            "terminal_rf2_kN": last_data["rp_rf2"],
            "rf_bottom_sum_y_kN": last_data["rf_bottom_sum_y"],
            "force_balance_residual_kN": (
                abs(last_data["rp_rf2"] + last_data["rf_bottom_sum_y"])
                if last_data["rp_rf2"] is not None else None
            ),
            "u_nodal_count": len(last_data["u_nodal"]),
            "gp_d_count": len(last_data["gp_d"]),
            "gp_h_count": len(last_data["gp_h"]),
            "gp_miseseri_count": len(last_data["gp_miseseri"]),
            "d_min": min(d_vals) if d_vals else None,
            "d_max": max(d_vals) if d_vals else None,
            "h_min": min(h_vals) if h_vals else None,
            "h_max": max(h_vals) if h_vals else None,
            "temporal_prev_to_last_min_delta_d": min_dd,
            "temporal_prev_to_last_min_key": min_dd_key,
            "temporal_violations_gt_1e7": violations,
            "u_nodal": last_data["u_nodal"],
            "gp_d": last_data["gp_d"],
            "gp_h": last_data["gp_h"],
            "gp_miseseri": last_data["gp_miseseri"],
        }
        with open(out_path, "w") as fh:
            json.dump(payload, fh)
        print("OK:", "u2=", payload["terminal_u2_mm"], "rf2=", payload["terminal_rf2_kN"],
              "bal=", payload["force_balance_residual_kN"],
              "d_min=", payload["d_min"], "d_max=", payload["d_max"],
              "min_dd=", min_dd, "viol=", violations)
    finally:
        odb.close()


if __name__ == "__main__":
    main()
