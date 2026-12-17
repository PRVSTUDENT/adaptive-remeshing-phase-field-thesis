"""Conformingly split oversized edges and incident cells in the Case 3 audit box."""
from collections import Counter
import json, math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/cost_analysis'))
from build_all_area_refined_decks import parse_msh
base = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild_116/region_refined_paired_mesh_review'
nodes, quads, tris = parse_msh(base / 'case3_paired.msh')
cells = list(quads.values()) + list(tris.values())
marked = set()
for c in cells:
    xy = [nodes[n] for n in c]
    x, y = sum(p[0] for p in xy)/len(xy), sum(p[1] for p in xy)/len(xy)
    if 9.5 <= x <= 50 and 40 <= y <= 75:
        for a,b in zip(c,c[1:]+c[:1]):
            if math.dist(nodes[a],nodes[b]) > .1425*(1+1e-10):
                marked.add(tuple(sorted((a,b))))
assert marked
mid = {}
for a,b in sorted(marked):
    i = len(nodes)+1
    nodes[i] = tuple((u+v)/2 for u,v in zip(nodes[a], nodes[b]))
    mid[(a,b)] = i
new = []
affected = 0
for c in cells:
    if not any(tuple(sorted((a,b))) in marked for a,b in zip(c,c[1:]+c[:1])):
        new.append(c)
        continue
    affected += 1
    ring = []
    for a,b in zip(c,c[1:]+c[:1]):
        ring.append(a)
        if tuple(sorted((a,b))) in mid:
            ring.append(mid[tuple(sorted((a,b)))])
    n = len(nodes)+1
    nodes[n] = (sum(nodes[v][0] for v in c)/len(c),sum(nodes[v][1] for v in c)/len(c))
    for a,b in zip(ring,ring[1:]+ring[:1]):
        new.append([a,b,n])
assert len(nodes) <= 200000 and len(new) <= 400000
out = base/'case3_local_refined.msh'
with out.open('w') as f:
    f.write('$MeshFormat\n2.2 0 8\n$EndMeshFormat\n$Nodes\n%d\n'%len(nodes))
    for n,(x,y) in sorted(nodes.items()): f.write('%d %.16g %.16g 0\n'%(n,x,y))
    f.write('$EndNodes\n$Elements\n%d\n'%len(new))
    for i,c in enumerate(new,1): f.write('%d %d 2 1 1 %s\n'%(i, 2 if len(c)==3 else 3, ' '.join(map(str,c))))
    f.write('$EndElements\n')
edges=Counter(tuple(sorted((a,b))) for c in new for a,b in zip(c,c[1:]+c[:1]))
assert max(edges.values()) <= 2
print(json.dumps({'marked_edges':len(marked),'affected_cells':affected,'nodes':len(nodes),'elements':len(new),'nonmanifold_edges':sum(v>2 for v in edges.values())}))
