#!/usr/bin/env python3
"""Compare fine-mesh boundary with the original Method C polygonal boundary."""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import sys
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader


def boundary(coords, conn):
    edges = Counter()
    for nodes in conn:
        for a, b in zip(nodes, nodes[1:] + nodes[:1]):
            edges[tuple(sorted((a, b)))] += 1
    bnd = [e for e, count in edges.items() if count == 1]
    graph = defaultdict(list)
    for a, b in bnd:
        graph[a].append(b)
        graph[b].append(a)
    if not all(len(v) == 2 for v in graph.values()):
        raise ValueError('nonmanifold boundary')
    visited = set()
    loops = 0
    for node in graph:
        if node not in visited:
            loops += 1
            stack = [node]
            while stack:
                cur = stack.pop()
                if cur not in visited:
                    visited.add(cur)
                    stack.extend(graph[cur])
    length = sum(math.dist(coords[a], coords[b]) for a, b in bnd)
    return bnd, graph, loops, length


def coarse_read(path):
    nodes, elems, mode = {}, [], None
    for raw in path.open(encoding='utf-8'):
        s = raw.strip()
        if not s or s.startswith('**'):
            continue
        if s.startswith('*'):
            u = s.upper()
            mode = 'node' if u.startswith('*NODE') else ('element' if u.startswith('*ELEMENT') and ('CPE4' in u or 'CPE3' in u) else None)
            continue
        a = [v.strip() for v in s.split(',') if v.strip()]
        if mode == 'node' and len(a) >= 3:
            nodes[int(a[0])] = (float(a[1]), float(a[2]))
        elif mode == 'element' and len(a) >= 4:
            elems.append(list(map(int, a[1:])))
    return nodes, elems


def max_point_segment_distance(points, segments):
    arr = np.asarray(segments, dtype=float)
    a, d = arr[:, 0, :], arr[:, 1, :] - arr[:, 0, :]
    norm = np.sum(d * d, axis=1)
    largest = 0.0
    for p in points:
        delta = np.asarray(p) - a
        t = np.clip(np.sum(delta * d, axis=1) / norm, 0.0, 1.0)
        distances = np.linalg.norm(delta - t[:, None] * d, axis=1)
        largest = max(largest, float(np.min(distances)))
    return largest


source = ROOT / 'models/computational_cost_analysis/case3/method_c/PK_METHOD_C_CASE3_COARSE_PHYS.inp'
coarse_nodes, coarse_elems = coarse_read(source)
fine = reader.parse_case1_inp_mesh(ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild/case3_source/PK_COST_CASE3_NORMAL.inp')
fine_nodes = fine['nodes']
ce, cg, cl, cp = boundary(coarse_nodes, coarse_elems)
fe, fg, fl, fp = boundary(fine_nodes, list(fine['quads'].values()) + list(fine['tris'].values()))
coarse_segments = [(coarse_nodes[a], coarse_nodes[b]) for a, b in ce]
fine_segments = [(fine_nodes[a], fine_nodes[b]) for a, b in fe]
fine_to_coarse = max_point_segment_distance((fine_nodes[n] for n in fg), coarse_segments)
coarse_to_fine = max_point_segment_distance((coarse_nodes[n] for n in cg), fine_segments)
ok = cl == fl and abs(cp - fp) <= 1e-6 and fine_to_coarse <= 1e-7 and coarse_to_fine <= 1e-7
out = {'status': 'PASS' if ok else 'FAIL', 'coarse_boundary_loops': cl, 'fine_boundary_loops': fl,
       'coarse_perimeter_mm': cp, 'fine_perimeter_mm': fp, 'fine_to_coarse_max_mm': fine_to_coarse,
       'coarse_to_fine_max_mm': coarse_to_fine,
       'scope': 'Boundary polygon agreement only; ideal circle test separately failed because circle arcs are piecewise-linear polygons.'}
(ROOT / 'project_coordination/NORMAL_BASELINES_R3_CASE3R_POLYGON_20261217.json').write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8')
print(json.dumps(out, indent=2))
sys.exit(0 if ok else 2)
