"""Local analysis of read-only cycle-audit NPZs (extracted 2026-12-14 from remote 1425070 ODBs).

Per selected cycle: terminal-step (last step) element-mean SDV1 connectivity at
thresholds 0.5/0.9/0.95/0.99 (edge adjacency via shared nodes), notch-seed and
right-boundary/hole-touching component tracking, raw extrema, front positions.
Also: C21->C22H delta-d localisation; evolution table across cycles.
Inputs: ../data/cycleXX_audit.npz. Outputs: ../tables/audited_evolution.json + console.
No Abaqus. Read-only w.r.t. source ODBs (extraction already done remotely).
"""
import json
import os
from collections import defaultdict, deque

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.abspath(os.path.join(HERE, ".."))
DATA = os.path.join(BASE, "data")
TAB = os.path.join(BASE, "tables")
os.makedirs(TAB, exist_ok=True)

CYCLES = [0, 1, 2, 3, 5, 8, 10, 12, 15, 18, 19, 20, 21, 22, 23, 25, 30, 40, 60]
HOLE = (36.5, 51.0)


def load_cycle(c):
    z = np.load(os.path.join(DATA, "cycle%02d_audit.npz" % c), allow_pickle=False)
    nlabels = z["nlabels"]
    npos = {int(l): i for i, l in enumerate(nlabels)}
    coords = z["ncoords"]
    econ_labs = [int(x) for x in z["econ_labels"]]
    etypes = [str(x) for x in z["econ_types"]]
    econn = z["econ_conn"]
    conn = {}
    for lab, typ, row in zip(econ_labs, etypes, econn):
        n = 3 if typ == "CPE3" else 4
        conn[lab] = [int(x) for x in row[:n]]
    # terminal SDV1 of last step present in NPZ keys term_<step>_SDV1_mean
    keys = [k for k in z.files if k.startswith("term_") and k.endswith("_SDV1_mean")]
    # last step = the one whose frames are final; NPZ has multiple steps: choose step with
    # max stored step order as in file insertion (term keys order = step order).
    step_tags = []
    for k in keys:
        tag = k[len("term_"):-len("_SDV1_mean")]
        step_tags.append(tag)
    last_tag = step_tags[-1]
    labs = [int(x) for x in z["term_%s_SDV1_labels" % last_tag]]
    means = z["term_%s_SDV1_mean" % last_tag]
    dmean = {l: float(v) for l, v in zip(labs, means)}
    # initial-frame SDV1 of first step too (restart-recorded state probe)
    init_d = {}
    ikeys = [k for k in z.files if k.startswith("init_") and k.endswith("_SDV1_mean")]
    if ikeys:
        itag = ikeys[0][len("init_"):-len("_SDV1_mean")]
        ilabs = [int(x) for x in z["init_%s_SDV1_labels" % itag]]
        imeans = z["init_%s_SDV1_mean" % itag]
        init_d = {l: float(v) for l, v in zip(ilabs, imeans)}
        init_step = itag
    else:
        init_step = None
    return {"coords": coords, "npos": npos, "conn": conn, "dmean": dmean,
            "last_tag": last_tag, "init_d": init_d, "init_tag": init_step,
            "all_tags": step_tags}


def adjacency(conn):
    edge2 = defaultdict(list)
    for eid, c in conn.items():
        n = len(c)
        for i in range(n):
            e = tuple(sorted((c[i], c[(i + 1) % n])))
            edge2[e].append(eid)
    adj = {eid: set() for eid in conn}
    for e, elems in edge2.items():
        for a in elems:
            for b in elems:
                if a != b:
                    adj[a].add(b)
    return adj


def components(adj, active):
    seen = set()
    comps = []
    for s in active:
        if s in seen:
            continue
        comp = set()
        dq = deque([s])
        seen.add(s)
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


def centroid(coords, npos, c):
    cc = [n for n in c if n in npos]
    xs = [coords[npos[n]][0] for n in cc]
    ys = [coords[npos[n]][1] for n in cc]
    return float(np.mean(xs)), float(np.mean(ys))


def analyse_state(cyc, label, dmean, coords, npos, conn, adj, seed_ids, right_ids, hole_ids):
    vals = np.array([dmean[e] for e in conn if e in dmean])
    out = {"cycle": cyc, "state": label,
           "extrema": {"min": float(vals.min()), "max": float(vals.max()),
                       "n_gt_1": int((vals > 1.0).sum()), "n_lt_0": int((vals < 0.0).sum()),
                       "n_elems_with_d": int(len(vals))}}
    out["thresholds"] = {}
    cents = {e: centroid(coords, npos, conn[e]) for e in conn}
    for thr in (0.5, 0.9, 0.95, 0.99):
        active = set(e for e in conn if e in dmean and dmean[e] >= thr)
        comps = components(adj, active)
        notch = set()
        for comp in comps:
            if comp & seed_ids:
                notch |= comp
        east = []
        for comp in comps:
            if (comp & hole_ids) and not (comp & seed_ids):
                east.append({"size": len(comp), "reaches_right": bool(comp & right_ids),
                             "max_cx": float(max(cents[e][0] for e in comp)),
                             "min_cx": float(min(cents[e][0] for e in comp))})
        east.sort(key=lambda d: -d["size"])
        out["thresholds"]["@%g" % thr] = {
            "n_active": len(active), "n_components": len(comps),
            "top_sizes": [len(x) for x in comps[:4]],
            "notch_size": len(notch),
            "notch_to_hole": bool(notch & hole_ids),
            "notch_to_right": bool(notch & right_ids),
            "notch_max_cx": float(max(cents[e][0] for e in notch)) if notch else None,
            "east_top": east[:2],
            "any_east_to_right": any(d["reaches_right"] for d in east),
        }
    return out


def main():
    results = {}
    loaded = {}
    for c in CYCLES:
        d = load_cycle(c)
        loaded[c] = d
        coords, npos, conn = d["coords"], d["npos"], d["conn"]
        adj = adjacency(conn)
        seed = set()
        right = set()
        hole = set()
        for eid, c_nodes in conn.items():
            cx, cy = centroid(coords, npos, c_nodes)
            if (cx - 10.0) ** 2 + (cy - 70.0) ** 2 <= 1.0:
                seed.add(eid)
            if any(coords[npos[n]][0] >= 64.999 for n in c_nodes if n in npos):
                right.add(eid)
            ds = [float(np.hypot(coords[npos[n]][0] - HOLE[0], coords[npos[n]][1] - HOLE[1])) for n in c_nodes if n in npos]
            if 9.70 <= min(ds) <= 10.30:
                hole.add(eid)
        term = analyse_state(c, "terminal_laststep(%s)" % d["last_tag"], d["dmean"], coords, npos, conn, adj, seed, right, hole)
        entry = {"mesh_elems": len(conn), "nodes": int(len(npos)),
                 "seed_n": len(seed), "right_n": len(right), "hole_n": len(hole),
                 "terminal": term}
        if d["init_d"]:
            entry["initial_firststep(%s)" % d["init_tag"]] = analyse_state(
                c, "initial_firststep", d["init_d"], coords, npos, conn, adj, seed, right, hole)
        results[str(c)] = entry
        t99 = term["thresholds"]["@0.99"]
        t50 = term["thresholds"]["@0.5"]
        print("C%02d elems=%d dmax=%.4f n>1=%d | @0.5 notch->hole=%s east->right=%s ncomp=%d | @0.99 east->right=%s east_maxx=%s" % (
            c, len(conn), term["extrema"]["max"], term["extrema"]["n_gt_1"],
            t50["notch_to_hole"], t50["any_east_to_right"], t50["n_components"],
            t99["any_east_to_right"],
            ("%.2f" % t99["east_top"][0]["max_cx"]) if t99["east_top"] else "none"))
    # C21 -> C22H delta on identical mesh (labels must match; verify)
    d21, d22 = loaded[21], loaded[22]
    common = sorted(set(d21["dmean"]) & set(d22["dmean"]) & set(d21["conn"]) & set(d22["conn"]))
    dd = np.array([d22["dmean"][e] - d21["dmean"][e] for e in common])
    cents = np.array([centroid(d21["coords"], d21["npos"], d21["conn"][e]) for e in common])
    lig = (cents[:, 0] >= 46.0) & (cents[:, 0] <= 65.0) & (np.abs(cents[:, 1] - 51.0) <= 12.0)
    idx = np.argsort(dd)[::-1][:10]
    delta = {"common": len(common),
             "mean": float(dd.mean()), "min": float(dd.min()), "max": float(dd.max()),
             "rms": float(np.sqrt(np.mean(dd ** 2))),
             "n_gt_005": int((dd > 0.05).sum()), "n_gt_05": int((dd > 0.5).sum()),
             "n_healing_beyond_1e7": int((dd < -1e-7).sum()),
             "lig_n": int(lig.sum()),
             "lig_mean_dd": float(dd[lig].mean()) if lig.any() else None,
             "lig_max_dd": float(dd[lig].max()) if lig.any() else None,
             "lig_frac_gt005": float((dd[lig] > 0.05).mean()) if lig.any() else None,
             "top10": [{"eid": int(common[i]), "dd": float(dd[i]),
                        "d21": float(d21["dmean"][common[i]]), "d22": float(d22["dmean"][common[i]]),
                        "cx": float(cents[i][0]), "cy": float(cents[i][1])} for i in idx]}
    results["delta_C21_to_C22H_terminal"] = delta
    print("DELTA C21->C22H:", json.dumps(delta, indent=1)[:1500])
    with open(os.path.join(TAB, "audited_evolution.json"), "w") as f:
        json.dump(results, f, indent=1, sort_keys=True)
    print("WROTE", os.path.join(TAB, "audited_evolution.json"))


if __name__ == "__main__":
    main()
