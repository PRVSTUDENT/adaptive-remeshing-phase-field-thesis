#!/usr/bin/env python3
"""Check seven-hole source mesh boundary points against the documented geometry."""
import json
import math
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader

source = ROOT / 'models/computational_cost_analysis/case5/normal/PK_COST_CASE5_NORMAL.inp'
mesh = reader.parse_case1_inp_mesh(source)
config = json.loads((ROOT / 'configs/remeshing/f1728_case5_seven_hole.json').read_text(encoding='utf-8'))
coords = list(mesh['nodes'].values())
holes = []
for hole in config['geometry']['voids']:
    distances = [math.hypot(x - hole['x'], y - hole['y']) for x, y in coords]
    tol = 1e-5
    holes.append({'name': hole['name'], 'centre_mm': [hole['x'], hole['y']], 'radius_mm': hole['r'],
                  'min_nodal_radius_mm': min(distances),
                  'nodes_within_1e-5_mm_of_nominal_circle': sum(abs(v - hole['r']) <= tol for v in distances),
                  'nodes_strictly_inside_by_more_than_1e-5_mm': sum(v < hole['r'] - tol for v in distances)})
out = {'nodes': len(coords), 'elements': len(mesh['quads']) + len(mesh['tris']),
       'bounds_mm': [min(p[0] for p in coords), max(p[0] for p in coords), min(p[1] for p in coords), max(p[1] for p in coords)],
       'holes': holes, 'bottom_nodes': len(mesh['n_bottom']), 'top_nodes': len(mesh['n_top']), 'pin_nodes': len(mesh['n_pin']),
       'scope': 'Nodal circle/bounds check only; does not prove element interiors or complete boundary topology.'}
out['status'] = 'PASS' if out['elements'] == 155054 and all(h['nodes_within_1e-5_mm_of_nominal_circle'] >= 16 and h['nodes_strictly_inside_by_more_than_1e-5_mm'] == 0 for h in holes) else 'FAIL'
(ROOT / 'project_coordination/NORMAL_BASELINES_R3_CASE4_GEOMETRY_20261217.json').write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8')
print(json.dumps(out, indent=2))
sys.exit(0 if out['status'] == 'PASS' else 2)
