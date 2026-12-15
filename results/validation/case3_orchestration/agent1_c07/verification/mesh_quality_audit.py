# -*- coding: utf-8 -*-
"""L02: mesh-quality audit of the EXISTING C07 receiver mesh (no regeneration).

Reads the already-published PK_METHOD_C_CASE3_CYCLE7_PHYS.inp (immutable,
0BE1B66C...) and computes standard element-quality metrics from its own
connectivity and coordinates: min/max signed Jacobian determinant, normalised
detJ, aspect ratio, min angle, negative/zero-area counts, plus unmapped-point
statistics parsed from the already-assembled deck's transferred fields.
The mesh is never regenerated or modified.
"""

import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.normpath(os.path.join(HERE, '..', '..', '..', '..', '..', 'models', 'pandey_kumar_mode1',
                                     '325_c22_restart_investigation', 'prospective_prep'))
PHYS = os.path.join(MODEL, 'PK_METHOD_C_CASE3_CYCLE7_PHYS.inp')
DECK = os.path.join(MODEL, 'PK_METHOD_C_CASE3_CYCLE7.inp')


def parse_inp(path):
    nodes, quads, tris = {}, [], []
    mode = None
    for raw in open(path, encoding='utf-8', errors='replace'):
        line = raw.rstrip('\n')
        if line.startswith('**') or not line.strip():
            continue
        if line.startswith('*'):
            up = line.upper()
            if up.startswith('*NODE'):
                mode = 'node'
            elif up.startswith('*ELEMENT') and 'CPE4' in up:
                mode = 'quad'
            elif up.startswith('*ELEMENT') and 'CPE3' in up:
                mode = 'tri'
            else:
                mode = None
            continue
        parts = [p.strip() for p in line.split(',')]
        if mode == 'node' and len(parts) >= 3:
            nodes[int(parts[0])] = (float(parts[1]), float(parts[2]))
        elif mode == 'quad' and len(parts) >= 5:
            quads.append([int(parts[i]) for i in range(1, 5)])
        elif mode == 'tri' and len(parts) >= 4:
            tris.append([int(parts[i]) for i in range(1, 4)])
    return nodes, quads, tris


def tri_metrics(p, q, r):
    ax, ay = q[0] - p[0], q[1] - p[1]
    bx, by = r[0] - p[0], r[1] - p[1]
    detJ = ax * by - ay * bx
    area = abs(detJ) / 2.0
    edges = [math.dist(p, q), math.dist(q, r), math.dist(r, p)]
    return detJ, area, edges


def angle_at(a, b, c):
    v1 = (b[0] - a[0], b[1] - a[1])
    v2 = (c[0] - a[0], c[1] - a[1])
    n1 = math.hypot(*v1)
    n2 = math.hypot(*v2)
    if n1 == 0 or n2 == 0:
        return 180.0
    cosv = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
    return math.degrees(math.acos(cosv))


def quad_metrics(coords):
    """Signed Jacobian determinants at the four corners of a bilinear quad."""
    dets = []
    areas = []
    for i in range(4):
        p = coords[i]
        q = coords[(i + 1) % 4]
        r = coords[(i + 2) % 4]
        det, area, _ = tri_metrics(p, q, r)
        dets.append(det)
        areas.append(area)
    # corner jacobian via cross of edge vectors at each corner
    corner = []
    for i in range(4):
        prev = coords[(i - 1) % 4]
        nxt = coords[(i + 1) % 4]
        v1 = (coords[i][0] - prev[0], coords[i][1] - prev[1])
        v2 = (nxt[0] - coords[i][0], nxt[1] - coords[i][1])
        corner.append(v1[0] * v2[1] - v1[1] * v2[0])
    # shoelace area
    area = 0.0
    for i in range(4):
        x1, y1 = coords[i]
        x2, y2 = coords[(i + 1) % 4]
        area += x1 * y2 - x2 * y1
    area = abs(area) / 2.0
    edges = [math.dist(coords[i], coords[(i + 1) % 4]) for i in range(4)]
    angles = [angle_at(coords[i], coords[(i + 1) % 4], coords[(i + 2) % 4]) for i in range(4)]
    return {'min_corner_detJ': min(corner), 'min_tri_detJ': min(dets), 'area': area,
            'max_edge': max(edges), 'min_edge': min(edges), 'min_angle': min(angles)}


def ref_quad_detJ_at_center(coords):
    """detJ at the element centre of the isoparametric mapping (xi=eta=0)."""
    dN = [(-0.25, -0.25), (0.25, -0.25), (0.25, 0.25), (-0.25, 0.25)]
    dxi = [sum(dN[i][0] * coords[i][j] for i in range(4)) for j in range(2)]
    deta = [sum(dN[i][1] * coords[i][j] for i in range(4)) for j in range(2)]
    return dxi[0] * deta[1] - dxi[1] * deta[0]


def transfer_stats():
    """Unmapped-point statistics from the assembled deck's transferred fields."""
    lines = open(DECK, encoding='utf-8', errors='replace').read().splitlines()
    idx = next(i for i, l in enumerate(lines) if l.upper().startswith('*INITIAL CONDITIONS, TYPE=SOLUTION'))
    records = []
    i = idx + 1
    while i < len(lines):
        line = lines[i]
        if line.startswith('*'):
            break
        if not line.strip():
            i += 1
            continue
        if ',' in line and line.split(',')[0].strip().isdigit():
            rec = [line]
            j = i + 1
            while j < len(lines) and not lines[j].startswith('*') and lines[j].strip() and \
                    not lines[j].split(',')[0].strip().isdigit():
                rec.append(lines[j])
                j += 1
            records.append(rec)
            i = j
        else:
            i += 1
    n = len(records)
    zero_h = 0
    h_max = 0.0
    deg_min = 1.0
    d_max = 0.0
    d_sum = 0.0
    for rec in records:
        vals = []
        for ln in rec:
            vals.extend(float(x) for x in ln.split(',') if x.strip())
        # assemble_coupled_deck SVAR layout (18 values per physical element):
        #  0-3   d_elem_avg x4
        #  4-7   h gp1..4    8-11  h gp1..4 (layer 2)
        #  12-13 d_elem_avg   14 deg    15 h1    16-17 0.0
        if len(vals) != 19:
            continue
        sv = vals[1:]
        h1 = sv[4:8]
        if all(v == 0.0 for v in h1):
            zero_h += 1
        h_max = max(h_max, max(h1))
        deg_min = min(deg_min, sv[14])
        d_max = max(d_max, sv[0])
        d_sum += sv[0]
    return {'n_initial_condition_records': n,
            'svar_values_per_record': 19,
            'h_gp_all_zero_records': zero_h,
            'h_gp_all_zero_fraction': (zero_h / float(n)) if n else None,
            'h_gp_max': h_max,
            'degradation_min': deg_min,
            'd_elem_avg_max': d_max,
            'd_elem_avg_mean': (d_sum / float(n)) if n else None}


def main():
    nodes, quads, tris = parse_inp(PHYS)
    used = set()
    for c in quads:
        used.update(c)
    for c in tris:
        used.update(c)
    qm = [quad_metrics([nodes[n] for n in c]) for c in quads]
    tm = [tri_metrics(*[nodes[n] for n in c]) for c in tris]
    center_detJ = [ref_quad_detJ_at_center([nodes[n] for n in c]) for c in quads]
    areas = [m['area'] for m in qm] + [m[1] for m in tm]
    aspect_tri = [max(m[2]) / min(m[2]) if min(m[2]) > 0 else float('inf') for m in tm]
    aspect_quad = [m['max_edge'] / m['min_edge'] for m in qm]
    report = {
        'record': 'C07_RECEIVER_MESH_QUALITY_AUDIT',
        'source_mesh': 'PK_METHOD_C_CASE3_CYCLE7_PHYS.inp (immutable, no regeneration)',
        'mesh_sha256': os.environ.get('C07_MESH_SHA', ''),
        'counts': {'nodes_declared': len(nodes), 'nodes_referenced': len(used),
                   'quads': len(quads), 'tris': len(tris), 'elements': len(quads) + len(tris),
                   'quad_percent': round(100.0 * len(quads) / (len(quads) + len(tris)), 4)},
        'jacobian': {
            'quad_min_center_detJ': min(center_detJ),
            'quad_max_center_detJ': max(center_detJ),
            'quad_min_corner_detJ': min(m['min_corner_detJ'] for m in qm),
            'tri_min_detJ': min(m[0] for m in tm),
            'tri_max_detJ': max(m[0] for m in tm),
            'n_negative_center_detJ': sum(1 for d in center_detJ if d <= 0),
            'n_negative_corner_detJ': sum(1 for m in qm if m['min_corner_detJ'] <= 0),
            'n_negative_tri_detJ': sum(1 for m in tm if m[0] <= 0),
        },
        'aspect_ratio': {'quad_max': max(aspect_quad), 'tri_max': max(aspect_tri),
                         'quad_mean': sum(aspect_quad) / len(aspect_quad)},
        'angles': {'quad_min_angle_deg': min(m['min_angle'] for m in qm),
                   'quad_max_angle_deg': max(angle_at([nodes[n] for n in c][1], [nodes[n] for n in c][2],
                                                      [nodes[n] for n in c][3]) for c in quads)},
        'area': {'sum': sum(areas), 'min': min(areas), 'max': max(areas),
                 'n_zero_area': sum(1 for a in areas if a <= 0)},
        'unmapped_points': transfer_stats(),
        'reference_quality_elsewhere': {
            'note': ('FACTORIAL_DEFINITIONS.json A1 (different F11 mesh, not this one): min detJ 0.0010809, '
                     'max aspect 5.424, GP coverage 86866/86866, fallback 0'),
            'applies_to_c07': False,
        },
    }
    out = os.path.join(HERE, '..', 'C07_L02_MESH_QUALITY_AUDIT.json')
    with open(out, 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(report, fh, indent=2)
        fh.write('\n')
    print(json.dumps({k: report[k] for k in ('counts', 'jacobian', 'aspect_ratio', 'unmapped_points')}, indent=2))
    return 0


if __name__ == '__main__':
    sys.exit(main())
