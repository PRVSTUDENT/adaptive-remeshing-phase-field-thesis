#!/usr/bin/env python3
"""Check signed T3 area and Q4 corner Jacobian for the case-4 fixed mesh."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader
mesh = reader.parse_case1_inp_mesh(ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild/case2_source/PK_COST_CASE2_NORMAL.inp')
nodes = mesh['nodes']
qmin, tmin, qbad, tbad = float('inf'), float('inf'), 0, 0
corners = [(-1., -1.), (1., -1.), (1., 1.), (-1., 1.)]
for conn in mesh['quads'].values():
    xy = [nodes[n] for n in conn]
    jac = []
    for xi, eta in corners:
        dx = [-(1-eta)/4, (1-eta)/4, (1+eta)/4, -(1+eta)/4]
        de = [-(1-xi)/4, -(1+xi)/4, (1+xi)/4, (1-xi)/4]
        a = sum(xy[i][0]*dx[i] for i in range(4))
        b = sum(xy[i][0]*de[i] for i in range(4))
        c = sum(xy[i][1]*dx[i] for i in range(4))
        d = sum(xy[i][1]*de[i] for i in range(4))
        jac.append(a*d-b*c)
    qmin = min(qmin, *jac)
    qbad += int(min(jac) <= 0)
for conn in mesh['tris'].values():
    a, b, c = [nodes[n] for n in conn]
    signed = ((b[0]-a[0])*(c[1]-a[1]) - (c[0]-a[0])*(b[1]-a[1])) / 2
    tmin = min(tmin, signed)
    tbad += int(signed <= 0)
out = {'status': 'PASS' if qbad == tbad == 0 else 'FAIL', 'quads': len(mesh['quads']),
       'triangles': len(mesh['tris']), 'minimum_q4_corner_jacobian': qmin, 'minimum_t3_signed_area': tmin,
       'nonpositive_quads': qbad, 'nonpositive_triangles': tbad}
(ROOT / 'project_coordination/NORMAL_BASELINES_R3_CASE2R_QUALITY_20261217.json').write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8')
print(json.dumps(out, indent=2))
sys.exit(0 if out['status'] == 'PASS' else 2)
