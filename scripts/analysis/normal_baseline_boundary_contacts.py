"""Intersect ODB-derived damaged-component nodes with exact deck boundary loops."""
from collections import Counter, defaultdict
from pathlib import Path
import hashlib, json, math, sys

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root/'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader

deck, field, out = map(Path, sys.argv[1:4])
mesh = reader.parse_case1_inp_mesh(deck)
edges = Counter()
for conn in list(mesh['quads'].values()) + list(mesh['tris'].values()):
    for a,b in zip(conn,conn[1:]+conn[:1]):
        edges[tuple(sorted((a,b)))] += 1
if any(n > 2 for n in edges.values()):
    raise ValueError('Nonmanifold mesh')
adj = defaultdict(set)
for (a,b), count in edges.items():
    if count == 1:
        adj[a].add(b); adj[b].add(a)
if any(len(v) != 2 for v in adj.values()):
    raise ValueError('Boundary is not a disjoint union of loops')
seen, loops = set(), []
for start in adj:
    if start in seen: continue
    group, todo = set(), [start]
    while todo:
        node = todo.pop()
        if node in group: continue
        group.add(node); todo.extend(adj[node]-group)
    seen.update(group)
    points = [mesh['nodes'][n] for n in group]
    perimeter = sum(math.dist(mesh['nodes'][a],mesh['nodes'][b]) for a in group for b in adj[a])/2
    loops.append({'node_set':group,'perimeter_mm':perimeter,
                  'bounds_mm':[min(p[0] for p in points),max(p[0] for p in points),
                               min(p[1] for p in points),max(p[1] for p in points)]})
loops.sort(key=lambda x:x['perimeter_mm'],reverse=True)
data=json.loads(field.read_text(encoding='utf-8'))
for i, loop in enumerate(loops):
    loop['type'] = 'outer_or_notch_boundary' if i == 0 else 'hole_boundary'
    loop['index'] = i
    loop['contacts'] = []
    for j, component in enumerate(data['components']):
        ids = {int(pair[1]) for pair in component['node_labels']}
        overlap = loop['node_set'] & ids
        if overlap:
            loop['contacts'].append({'component':j,'boundary_nodes_shared':len(overlap)})
    loop['nodes'] = len(loop.pop('node_set'))
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest().upper()
result={'deck_sha256':sha(deck),'damage_json_sha256':sha(field),
        'odb_sha256':data['odb_sha256'],'step':data['step'],
        'increment_number':data['increment_number'],'threshold_element_mean':data['threshold_element_mean'],
        'component_count':data['component_count'],'boundary_loops':loops,
        'limitation':'Node contact of thresholded elements with a boundary loop; not by itself proof of a connected crack from the initial notch or structural severance.'}
out.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result,indent=2))
