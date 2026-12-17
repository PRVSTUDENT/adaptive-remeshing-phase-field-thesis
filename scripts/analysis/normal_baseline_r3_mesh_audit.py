#!/usr/bin/env python3
"""Measure max element-edge lengths in declared fixed reference audit regions."""
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader

cases = {
    'case2': {'source': 'case2', 'bounds': [0.48, 0.80, 0.48, 0.78], 'l0': 0.0075},
    'case4': {'source': 'case5', 'bounds': [0.05, 0.95, 0.25, 0.75], 'l0': 0.008},
    'case3': {'source': 'case3', 'bounds': [9.5, 50.0, 40.0, 75.0], 'l0': 0.285},
}
out = {}
for name, cfg in cases.items():
    source = ROOT / f"models/computational_cost_analysis/{cfg['source']}/normal/PK_COST_{cfg['source'].upper()}_NORMAL.inp"
    mesh = reader.parse_case1_inp_mesh(source)
    edges = []
    for connectivity in (mesh['quads'], mesh['tris']):
        for conn in connectivity.values():
            xy = [mesh['nodes'][n] for n in conn]
            x = sum(p[0] for p in xy) / len(xy)
            y = sum(p[1] for p in xy) / len(xy)
            xmin, xmax, ymin, ymax = cfg['bounds']
            if xmin <= x <= xmax and ymin <= y <= ymax:
                edges.append(max(math.dist(xy[i], xy[(i + 1) % len(xy)]) for i in range(len(xy))))
    assert edges
    edges.sort()
    lim = cfg['l0'] / 2
    out[name] = {'audit_region_centroid_bbox_mm': cfg['bounds'], 'h_definition': 'maximum element edge',
                 'elements_in_region': len(edges), 'l0_over_2_mm': lim, 'max_edge_mm': edges[-1],
                 'p95_edge_mm': edges[int(0.95 * (len(edges) - 1))], 'elements_over_limit': sum(v > lim * (1 + 1e-10) for v in edges),
                 'note': 'Centroid box is an explicit audit region, not a proof of all future crack locations.'}
    print(name, out[name], flush=True)
path = ROOT / 'project_coordination/NORMAL_BASELINES_R3_MESH_AUDIT_20261217.json'
path.write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8')
