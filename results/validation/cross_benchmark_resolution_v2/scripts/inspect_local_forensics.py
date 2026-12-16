# -*- coding: utf-8 -*-
"""Inspect local Case 1/2/4 geometries, summary JSONs, and MSG error nodes."""
import json
import math
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[4]


def parse_inp_nodes_and_sets(path):
    nodes = {}
    nsets = {}
    elsets = {}
    el_groups = {}
    cur_sec = None
    cur_arg = None
    cur_eltype = None
    is_gen = False
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = raw.strip()
        if not s or s.startswith("**"):
            continue
        if s.startswith("*"):
            up = s.upper()
            parts = [p.strip() for p in up.split(",")]
            kw = parts[0]
            cur_sec = kw
            cur_arg = None
            is_gen = ("GENERATE" in parts)
            if kw == "*NSET":
                for p in parts[1:]:
                    if p.startswith("NSET="):
                        cur_arg = p.split("=", 1)[1].strip()
                        nsets.setdefault(cur_arg, [])
            elif kw == "*ELSET":
                for p in parts[1:]:
                    if p.startswith("ELSET="):
                        cur_arg = p.split("=", 1)[1].strip()
                        elsets.setdefault(cur_arg, [])
            elif kw == "*ELEMENT":
                elset_nm = None
                cur_eltype = None
                for p in parts[1:]:
                    if p.startswith("ELSET="):
                        elset_nm = p.split("=", 1)[1].strip()
                    elif p.startswith("TYPE="):
                        cur_eltype = p.split("=", 1)[1].strip()
                cur_arg = (cur_eltype or "UNKNOWN", elset_nm or "DEFAULT")
                el_groups.setdefault(cur_arg, {})
            continue
        vals = [x.strip() for x in s.split(",") if x.strip()]
        if cur_sec == "*NODE" and len(vals) >= 3:
            nodes[int(vals[0])] = (float(vals[1]), float(vals[2]))
        elif cur_sec == "*ELEMENT":
            eid = int(vals[0])
            el_groups[cur_arg][eid] = [int(v) for v in vals[1:]]
        elif cur_sec == "*NSET" and cur_arg is not None:
            if is_gen and len(vals) >= 3 and vals[0].lstrip("-").isdigit():
                a, b, inc = int(vals[0]), int(vals[1]), int(vals[2])
                nsets[cur_arg].extend(range(a, b + 1, inc))
            else:
                nsets[cur_arg].extend(int(v) if v.lstrip("-").isdigit() else v for v in vals)
        elif cur_sec == "*ELSET" and cur_arg is not None:
            if is_gen and len(vals) >= 3 and vals[0].lstrip("-").isdigit():
                a, b, inc = int(vals[0]), int(vals[1]), int(vals[2])
                elsets[cur_arg].extend(range(a, b + 1, inc))
            else:
                elsets[cur_arg].extend(int(v) if v.lstrip("-").isdigit() else v for v in vals)
    return nodes, el_groups, nsets, elsets


def find_boundary_loops(nodes, quads, tris):
    from collections import Counter, defaultdict
    edge_cnt = Counter()
    for conn in list(quads.values()) + list(tris.values()):
        k = len(conn)
        for i in range(k):
            a, b = conn[i], conn[(i + 1) % k]
            e = (a, b) if a < b else (b, a)
            edge_cnt[e] += 1
    badj = defaultdict(list)
    for (a, b), c in edge_cnt.items():
        if c == 1:
            badj[a].append(b)
            badj[b].append(a)
    seen = set()
    loops = []
    for start in sorted(badj):
        if start in seen:
            continue
        cur = start
        prev = None
        loop = []
        while True:
            seen.add(cur)
            loop.append(cur)
            nbrs = [n for n in badj[cur] if n != prev]
            if not nbrs or (nbrs[0] == start and len(loop) > 2):
                break
            nxt = nbrs[0] if nbrs[0] not in seen else None
            if nxt is None:
                break
            prev, cur = cur, nxt
        pts = [nodes[n] for n in loop]
        cx = sum(p[0] for p in pts) / len(pts)
        cy = sum(p[1] for p in pts) / len(pts)
        rs = [math.hypot(p[0] - cx, p[1] - cy) for p in pts]
        loops.append({
            "n_verts": len(loop),
            "cx": round(cx, 6),
            "cy": round(cy, 6),
            "r_min": round(min(rs), 6),
            "r_max": round(max(rs), 6),
            "xmin": round(min(p[0] for p in pts), 6),
            "xmax": round(max(p[0] for p in pts), 6),
            "ymin": round(min(p[1] for p in pts), 6),
            "ymax": round(max(p[1] for p in pts), 6),
        })
    return loops


def main():
    out = {}
    c4_sum = json.loads((REPO_ROOT / "results/validation/cross_benchmark_regression_v1/c4_1429163_f1721_ext_summary.json").read_text(encoding="utf-8"))
    sn = c4_sum.get("sampled_sdv_snapshots", [])
    curve = c4_sum.get("curve", [])
    peak_pt = max(curve, key=lambda r: r["rf2_rp_kN"]) if curve else None
    out["case4_1429163_summary"] = {
        "n_phys_elements": c4_sum.get("n_phys_elements"),
        "n_curve_frames": c4_sum.get("n_curve_frames"),
        "curve_keys": list(curve[0].keys()) if curve else [],
        "peak_curve": peak_pt,
        "curve_tail_5": curve[-5:] if curve else [],
        "last_5_snapshots": sn[-5:],
        "healing_snapshots": [s for s in sn if s.get("step_viol_1e7", 0) > 0][:5],
        "extra_keys": {k: v for k, v in c4_sum.items() if k not in ("sampled_sdv_snapshots", "curve")},
    }

    decks = {
        "case1_coarse": REPO_ROOT / "models/pandey_kumar_mode1/291_method_c_case1/PK_METHOD_C_CASE1_COARSE_PHYS.inp",
        "case2_coarse": REPO_ROOT / "models/pandey_kumar_mode1/292_method_c_case2/PK_METHOD_C_CASE2_COARSE_PHYS.inp",
        "case4_f1721_ext": REPO_ROOT / "models/pandey_kumar_mode1/334_crossbench_committed_obstacle_v1/PK_C4_COMMITTED_EXT_T1.inp",
    }
    for name, path in decks.items():
        nodes, el_groups, nsets, elsets = parse_inp_nodes_and_sets(path)
        quads = {}
        tris = {}
        # Physical mesh corresponds to PHASE/UMATELEM (take U1 / U3 or lowest ID set)
        for (et, es), d in el_groups.items():
            if es.startswith("PHASE_QUAD") or (name != "case4_f1721_ext" and len(next(iter(d.values()))) == 4 and not quads):
                quads.update(d)
            elif es.startswith("PHASE_TRI") or (name != "case4_f1721_ext" and len(next(iter(d.values()))) == 3 and not tris):
                tris.update(d)
        # For coarse phys decks with 1 layer of elements (no PHASE_ prefix)
        if not quads and not tris:
            for (et, es), d in el_groups.items():
                sample = next(iter(d.values()))
                if len(sample) == 4 and et in ("CPE4", "CPE4R", "U1"):
                    quads.update(d)
                elif len(sample) == 3 and et in ("CPE3", "U3"):
                    tris.update(d)
        loops = find_boundary_loops(nodes, quads, tris)
        info = {
            "n_nodes": len(nodes),
            "n_quads": len(quads),
            "n_tris": len(tris),
            "el_groups": {f"{k[0]}:{k[1]}": len(v) for k, v in el_groups.items()},
            "nsets": {k: len(v) for k, v in nsets.items()},
            "x_bounds": [min(v[0] for v in nodes.values()), max(v[0] for v in nodes.values())],
            "y_bounds": [min(v[1] for v in nodes.values()), max(v[1] for v in nodes.values())],
            "boundary_loops": loops,
        }
        if name == "case4_f1721_ext":
            info["msg_failure_nodes"] = {str(nid): nodes.get(nid) for nid in (2406, 10789, 7868)}
        out[name] = info

    out_path = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2/local_forensics_summary.json"
    out_path.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
