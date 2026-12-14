"""Read-only Cycle 21/22 crack-completion analysis for Case 3 Method C supervisor report.

Inputs (archived, never modified):
  - results/validation/case3_c22_parallel_investigation/case3_cycle21_authenticated_donor.npz
        physical element labels; fields u, d_nodes (GP-MEAN RECONSTRUCTION, not nodal DOF3),
        dmean_q/dmean_t (authentic element-mean SDV1), hq/ht (trial-history proxy), q_eids/t_eids
  - .../case3_cycle22_donor_probe.npz  (historical C22 Step-1-Hold inc1, frameValue 1.0)
        CPE labels (physical+53222); fields u, d_nodal (reconstruction), d_gp_quad/d_gp_tri
        (authentic element-mean SDV1 replicated per GP), q_conn/t_conn, meta
  - .../PK_METHOD_C_CASE3_CYCLE21.inp / CYCLE22.inp  (node coords + connectivity, read-only parse)

Outputs: tables/crack_completion_summary.json + CSVs in ../tables/.
No Abaqus execution. No writes outside this documentation directory.
"""
import json
import os
import re
import sys
from collections import deque

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
INV = os.path.join(ROOT, "results", "validation", "case3_c22_parallel_investigation")
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "tables"))
os.makedirs(OUT, exist_ok=True)
OFFSET = 53222


def parse_inp_nodes_conn(path):
    nodes, qconn, tconn = {}, {}, {}
    mode = None
    with open(path, "r", errors="replace") as f:
        for line in f:
            s = line.strip()
            if s.startswith("*"):
                u = s.upper()
                if u.startswith("*NODE"):
                    mode = "node"
                elif u.startswith("*ELEMENT"):
                    mode = "elem_q" if ("TYPE=U1" in u or "TYPE=CPE4" in u) else ("elem_t" if ("TYPE=U3" in u or "TYPE=CPE3" in u) else "other")
                else:
                    mode = None
                continue
            if mode == "node":
                p = [x.strip() for x in s.split(",")]
                if len(p) >= 3 and p[0].isdigit():
                    nodes[int(p[0])] = (float(p[1]), float(p[2]))
            elif mode in ("elem_q", "elem_t"):
                p = [x.strip() for x in s.split(",")]
                if p and p[0].lstrip("-").isdigit():
                    eid = int(p[0])
                    conn = [int(x) for x in p[1:] if x]
                    if mode == "elem_q" and len(conn) >= 4:
                        qconn[eid] = conn[:4]
                    elif mode == "elem_t" and len(conn) >= 3:
                        tconn[eid] = conn[:3]
    return nodes, qconn, tconn


def build_adjacency(qconn, tconn):
    """Element adjacency via shared edge (2 common nodes). Returns dict eid->set."""
    from collections import defaultdict
    edge_to_elems = defaultdict(list)
    all_conn = {}
    for eid, c in qconn.items():
        all_conn[eid] = c
        n = len(c)
        for i in range(n):
            e = tuple(sorted((c[i], c[(i + 1) % n])))
            edge_to_elems[e].append(eid)
    for eid, c in tconn.items():
        all_conn[eid] = c
        for i in range(3):
            e = tuple(sorted((c[i], c[(i + 1) % 3])))
            edge_to_elems[e].append(eid)
    adj = {eid: set() for eid in all_conn}
    for e, elems in edge_to_elems.items():
        for a in elems:
            for b in elems:
                if a != b:
                    adj[a].add(b)
    return adj, all_conn


def connected_sets(adj, active):
    seen = set()
    comps = []
    for start in active:
        if start in seen:
            continue
        comp = set()
        dq = deque([start])
        seen.add(start)
        while dq:
            cur = dq.popleft()
            comp.add(cur)
            for nb in adj.get(cur, ()):
                if nb in active and nb not in seen:
                    seen.add(nb)
                    dq.append(nb)
        comps.append(comp)
    comps.sort(key=len, reverse=True)
    return comps


def main():
    nodes, qconn21, tconn21 = parse_inp_nodes_conn(os.path.join(INV, "PK_METHOD_C_CASE3_CYCLE21.inp"))
    nodes22, qconn22, tconn22 = parse_inp_nodes_conn(os.path.join(INV, "PK_METHOD_C_CASE3_CYCLE22.inp"))
    ident = {
        "nodes_equal": nodes == nodes22,
        "n_nodes_21": len(nodes), "n_nodes_22": len(nodes22),
        "n_q_21": len(qconn21), "n_q_22": len(qconn22),
        "n_t_21": len(tconn21), "n_t_22": len(tconn22),
        "qconn_equal": qconn21 == qconn22, "tconn_equal": tconn21 == tconn22,
    }
    print("MESH IDENTITY:", ident)

    a = np.load(os.path.join(INV, "case3_cycle21_authenticated_donor.npz"))
    b = np.load(os.path.join(INV, "case3_cycle22_donor_probe.npz"))
    # C21: physical labels in file order -> map eid->dmean
    d21 = {}
    for eid, v in zip(a["q_eids"], a["dmean_q"]):
        d21[int(eid)] = float(v)
    for eid, v in zip(a["t_eids"], a["dmean_t"]):
        d21[int(eid)] = float(v)
    # C22H: CPE labels -> physical; element-mean = mean of 4 GP values (replicated SDV1)
    d22 = {}
    for eid_cpe, gp in zip(b["q_eids"], b["d_gp_quad"]):
        d22[int(eid_cpe) - OFFSET] = float(np.mean(gp))
    for eid_cpe, v in zip(b["t_eids"], b["d_gp_tri"]):
        d22[int(eid_cpe) - OFFSET] = float(v)
    common = sorted(set(d21) & set(d22))
    print(f"common elements: {len(common)} (C21 {len(d21)}, C22H {len(d22)})")

    adj, allconn = build_adjacency(qconn21, tconn21)
    coords = np.array([nodes[n] for n in sorted(nodes)])
    coord_of = nodes

    def elem_centroid(eid):
        c = allconn[eid]
        xs = [coord_of[n][0] for n in c]
        ys = [coord_of[n][1] for n in c]
        return float(np.mean(xs)), float(np.mean(ys))

    # Notch seed elements: centroid within 1.0 mm of tip (10,70); also elements touching x<=10.2 & |y-70|<=0.6
    seed = set()
    for eid in common:
        cx, cy = elem_centroid(eid)
        if (cx - 10.0) ** 2 + (cy - 70.0) ** 2 <= 1.0 ** 2:
            seed.add(eid)
    # Right boundary elements: any node on x=65 edge
    right = set(e for e in common if any(coord_of[n][0] >= 64.999 for n in allconn[e]))
    # Central-hole boundary elements: any node within 10.15 mm of (36.5,51) with min node dist >= 9.85
    hole = set()
    for eid in common:
        ds = [np.hypot(coord_of[n][0] - 36.5, coord_of[n][1] - 51.0) for n in allconn[eid]]
        if min(ds) <= 10.30 and min(ds) >= 9.70:
            hole.add(eid)
    print(f"seed={len(seed)} right={len(right)} hole={len(hole)}")

    summary = {"mesh_identity": ident, "common_elements": len(common),
               "seed_elems": len(seed), "right_elems": len(right), "hole_elems": len(hole),
               "thresholds": {}, "d_extrema": {}}
    for name, dd in (("C21_end", d21), ("C22H_hold_inc1", d22)):
        vals = np.array([dd[e] for e in common])
        summary["d_extrema"][name] = {
            "min": float(vals.min()), "max": float(vals.max()),
            "n_gt_1": int((vals > 1.0).sum()), "n_lt_0": int((vals < 0.0).sum()),
            "n_ge_0.5": int((vals >= 0.5).sum()), "n_ge_0.9": int((vals >= 0.9).sum()),
            "n_ge_0.95": int((vals >= 0.95).sum()), "n_ge_0.99": int((vals >= 0.99).sum()),
        }
        for thr in (0.5, 0.9, 0.95, 0.99):
            active = set(e for e in common if dd[e] >= thr)
            comps = connected_sets(adj, active)
            notch_comp = set()
            for c in comps:
                if c & seed:
                    notch_comp |= c
            reaches_hole = bool(notch_comp & hole)
            reaches_right = bool(notch_comp & right)
            tip_x = None
            if notch_comp:
                tip_x = float(max(elem_centroid(e)[0] for e in notch_comp))
            # Eastern ligament component(s): touch central hole on its east side, track to right edge.
            # (Element adjacency cannot cross the hole void, so notch->hole and hole->right are
            # necessarily distinct components; functional severance = both present + no intact bridge.)
            east = []
            for c in comps:
                if c & hole and not (c & seed):
                    east.append({
                        "size": len(c), "reaches_right_boundary": bool(c & right),
                        "min_cx": float(min(elem_centroid(e)[0] for e in c)),
                        "max_cx": float(max(elem_centroid(e)[0] for e in c)),
                    })
            east.sort(key=lambda d: -d["size"])
            summary["thresholds"][f"{name}@{thr}"] = {
                "threshold": thr, "n_active": len(active), "n_components": len(comps),
                "largest_component": len(comps[0]) if comps else 0,
                "component_sizes_top5": [len(c) for c in comps[:5]],
                "notch_connected_size": len(notch_comp),
                "notch_connected_reaches_central_hole": reaches_hole,
                "notch_connected_reaches_right_boundary": reaches_right,
                "notch_connected_max_centroid_x_mm": tip_x,
                "eastern_hole_components": east[:3],
                "any_eastern_component_reaches_right": any(d["reaches_right_boundary"] for d in east),
            }

    # Delta-d C21 -> C22H (historical hold inc1)
    dd = np.array([d22[e] - d21[e] for e in common])
    cents = np.array([elem_centroid(e) for e in common])
    lig = (cents[:, 0] >= 46.0) & (cents[:, 0] <= 65.0) & (np.abs(cents[:, 1] - 51.0) <= 12.0)
    summary["delta_d_C21_to_C22H"] = {
        "mean": float(dd.mean()), "min": float(dd.min()), "max": float(dd.max()),
        "rms": float(np.sqrt(np.mean(dd ** 2))),
        "n_gt_0.05": int((dd > 0.05).sum()), "frac_gt_0.05": float((dd > 0.05).mean()),
        "n_gt_0.5": int((dd > 0.5).sum()),
        "n_healing_beyond_1e-7": int((dd < -1e-7).sum()),
        "min_delta": float(dd.min()),
        "ligament_band_n": int(lig.sum()),
        "ligament_band_mean_dd": float(dd[lig].mean()) if lig.any() else None,
        "ligament_band_max_dd": float(dd[lig].max()) if lig.any() else None,
        "ligament_band_frac_dd_gt_0.05": float((dd[lig] > 0.05).mean()) if lig.any() else None,
        "ligament_band_C21_dmean_max": float(np.max([d21[e] for e, m in zip(common, lig) if m])) if lig.any() else None,
        "ligament_band_C21_frac_ge_0.9": float(np.mean([d21[e] >= 0.9 for e, m in zip(common, lig) if m])) if lig.any() else None,
    }
    # Top delta-d elements (localisation check)
    idx = np.argsort(dd)[::-1][:15]
    summary["delta_d_top15"] = [
        {"eid_physical": int(common[i]), "dd": float(dd[i]), "d21": float(d21[common[i]]),
         "d22": float(d22[common[i]]), "cx": float(cents[i][0]), "cy": float(cents[i][1])}
        for i in idx]
    # GP spread within quad elements for C22H (SDV1 replication check)
    spread = b["d_gp_quad"].max(axis=1) - b["d_gp_quad"].min(axis=1)
    summary["C22H_quad_GP_spread"] = {"max": float(spread.max()), "mean": float(spread.mean()),
                                     "frac_zero": float((spread == 0).mean())}

    with open(os.path.join(OUT, "crack_completion_summary.json"), "w") as f:
        json.dump(summary, f, indent=1, sort_keys=True)
    # Per-element CSV for plotting reuse
    with open(os.path.join(OUT, "cycle21_22_element_damage.csv"), "w") as f:
        f.write("eid_physical,cx_mm,cy_mm,d_C21_elementmean,d_C22H_elementmean,delta_d\n")
        for e, c, dv in zip(common, cents, dd):
            f.write(f"{e},{c[0]:.6f},{c[1]:.6f},{d21[e]:.8f},{d22[e]:.8f},{dv:.8f}\n")
    print(json.dumps(summary["thresholds"], indent=1))
    print(json.dumps(summary["delta_d_C21_to_C22H"], indent=1))
    print("TOP15:", json.dumps(summary["delta_d_top15"][:5], indent=1))
    print("DONE", OUT)


if __name__ == "__main__":
    sys.exit(main())
