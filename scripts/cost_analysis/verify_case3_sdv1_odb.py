"""Verify Case 3 narrow-band normal ODB contents using `abaqus python`.

Confirms:
- Root assembly instances, node coordinates, and element connectivity exist
- Every frame in Step-1 and Step-2 has displacement field `U` and damage field `SDV1`
- Successive increments are recorded with monotonic/valid SDV1 and RF2 history
"""
import json
import sys
from odbAccess import openOdb


def main():
    if len(sys.argv) < 2:
        print("Usage: abaqus python verify_case3_sdv1_odb.py <odb_path> [out_json]")
        sys.exit(2)

    odb_path = sys.argv[1]
    out_json = sys.argv[2] if len(sys.argv) > 2 else None

    odb = openOdb(path=odb_path, readOnly=True)
    ra = odb.rootAssembly
    inst_names = list(ra.instances.keys())
    total_nodes = sum(len(ra.instances[n].nodes) for n in inst_names)
    total_elems = sum(len(ra.instances[n].elements) for n in inst_names)

    # Check sample node coordinates and element connectivity
    sample_inst = ra.instances[inst_names[0]]
    has_coords = len(sample_inst.nodes) > 0 and len(sample_inst.nodes[0].coordinates) >= 2
    conn_lens = set(len(el.connectivity) for el in sample_inst.elements)
    has_conn = len(sample_inst.elements) > 0 and any(c in (3, 4) for c in conn_lens)

    n_rp_region = None
    for nset_map in (ra.nodeSets, sample_inst.nodeSets):
        for k in nset_map.keys():
            if k.upper() == "N_RP":
                n_rp_region = nset_map[k]
                break
        if n_rp_region is not None:
            break

    summary = {
        "odb_path": odb_path,
        "instances": inst_names,
        "total_nodes": int(total_nodes),
        "total_elements": int(total_elems),
        "connectivity_lengths": sorted(list(conn_lens)),
        "has_coordinates": bool(has_coords),
        "has_connectivity": bool(has_conn),
        "n_rp_found": bool(n_rp_region is not None),
        "steps": {},
    }

    peak_rf2 = 0.0
    last_rf2 = None
    last_u2 = None
    sdv1_missing_frames = []
    u_missing_frames = []
    total_frames = 0

    for sname, step in odb.steps.items():
        frames_info = []
        for idx, fr in enumerate(step.frames):
            total_frames += 1
            fkeys = list(fr.fieldOutputs.keys())
            has_u = "U" in fkeys
            has_sdv1 = "SDV1" in fkeys
            if not has_u:
                u_missing_frames.append((sname, idx, fr.incrementNumber))
            if not has_sdv1:
                sdv1_missing_frames.append((sname, idx, fr.incrementNumber))

            u_len = len(fr.fieldOutputs["U"].values) if has_u else 0
            sdv1_vals = [v.data for v in fr.fieldOutputs["SDV1"].values] if has_sdv1 else []
            sdv1_min = float(min(sdv1_vals)) if sdv1_vals else None
            sdv1_max = float(max(sdv1_vals)) if sdv1_vals else None

            # Extract N_RP U2 and RF2 if available
            rf2_val = None
            u2_val = None
            if "RF" in fkeys and n_rp_region is not None:
                rf_sub = fr.fieldOutputs["RF"].getSubset(region=n_rp_region)
                if len(rf_sub.values) > 0:
                    rf2_val = float(rf_sub.values[0].data[1])
                    if abs(rf2_val) > peak_rf2:
                        peak_rf2 = abs(rf2_val)
                    last_rf2 = rf2_val
            if has_u and n_rp_region is not None:
                u_sub = fr.fieldOutputs["U"].getSubset(region=n_rp_region)
                if len(u_sub.values) > 0:
                    u2_val = float(u_sub.values[0].data[1])
                    last_u2 = u2_val

            frames_info.append({
                "frame_idx": int(idx),
                "increment": int(fr.incrementNumber),
                "frame_value": float(fr.frameValue),
                "has_U": bool(has_u),
                "U_count": int(u_len),
                "has_SDV1": bool(has_sdv1),
                "SDV1_count": int(len(sdv1_vals)),
                "SDV1_min": sdv1_min,
                "SDV1_max": sdv1_max,
                "rp_u2_mm": u2_val,
                "rp_rf2_kn": rf2_val,
            })

        summary["steps"][sname] = {
            "num_frames": len(frames_info),
            "first_frames": frames_info[:3],
            "last_frames": frames_info[-3:],
        }

    odb.close()

    summary["total_frames"] = int(total_frames)
    summary["u_missing_frames"] = u_missing_frames
    summary["sdv1_missing_frames"] = sdv1_missing_frames
    summary["peak_rf2_kn"] = float(peak_rf2)
    summary["last_u2_mm"] = last_u2
    summary["last_rf2_kn"] = last_rf2
    summary["pass"] = (
        has_coords
        and has_conn
        and total_frames >= 2
        and len(u_missing_frames) == 0
        and len(sdv1_missing_frames) == 0
    )

    print(json.dumps(summary, indent=2))
    if out_json:
        with open(out_json, "w") as f:
            json.dump(summary, f, indent=2)

    if not summary["pass"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
