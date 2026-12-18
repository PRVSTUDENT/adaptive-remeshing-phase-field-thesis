"""Read a completed normal-baseline ODB with Abaqus Python; report SDV1 components.

Usage: abaqus python normal_baseline_odb_components.py INPUT.odb NPHYS OUT.json
Threshold is element-average SDV1 >= 0.5; connectivity requires a shared edge.
Only visualization-layer elements (labels 2*NPHYS+1 .. 3*NPHYS) are included.
"""
from __future__ import print_function
from collections import defaultdict
import hashlib
import json
import sys
from odbAccess import openOdb

odb_path, nphys, out_path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
odb = openOdb(path=odb_path, readOnly=True)
try:
    step_name = list(odb.steps.keys())[-1]
    step = odb.steps[step_name]
    frame = step.frames[-1]
    fields = frame.fieldOutputs
    if 'SDV1' in fields:
        field, mode = fields['SDV1'], 'SDV1'
    elif 'SDV' in fields:
        field, mode = fields['SDV'], 'SDV[0]'
    else:
        raise RuntimeError('No SDV1 or SDV field in final frame; no damage inferred')
    sums, counts = defaultdict(float), defaultdict(int)
    for v in field.values:
        label = int(v.elementLabel)
        if not (2*nphys < label <= 3*nphys):
            continue
        data = v.data
        damage = float(data if mode == 'SDV1' else data[0])
        key = (v.instance.name, label)
        sums[key] += damage
        counts[key] += 1
    if not counts:
        raise RuntimeError('No visualization-layer SDV values matched the declared NPHYS')
    avg = dict((k, sums[k]/counts[k]) for k in sums)
    marked = set(k for k in avg if avg[k] >= 0.5)
    conns, coords = {}, {}
    for name in set(k[0] for k in marked):
        inst = odb.rootAssembly.instances[name]
        for node in inst.nodes:
            coords[(name, node.label)] = (float(node.coordinates[0]), float(node.coordinates[1]))
        for e in inst.elements:
            key = (name, e.label)
            if key in marked:
                conns[key] = tuple(e.connectivity)
    if len(conns) != len(marked):
        raise RuntimeError('Damage values and element topology did not match')
    by_edge = defaultdict(list)
    for key, conn in conns.items():
        for a,b in zip(conn,conn[1:]+conn[:1]):
            by_edge[(key[0], min(a,b), max(a,b))].append(key)
    neighbors = defaultdict(set)
    for values in by_edge.values():
        for a in values:
            neighbors[a].update(v for v in values if v != a)
    seen, components = set(), []
    for first in sorted(marked):
        if first in seen:
            continue
        stack, group = [first], []
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur); group.append(cur); stack.extend(neighbors[cur]-seen)
        nodes = set((k[0], n) for k in group for n in conns[k])
        xy = [coords[n] for n in nodes]
        centroids = []
        for key in group:
            pts = [coords[(key[0], n)] for n in conns[key]]
            centroids.append([sum(p[0] for p in pts)/len(pts),
                              sum(p[1] for p in pts)/len(pts), avg[key]])
        components.append({'elements':len(group),'nodes':len(nodes),
                           'node_labels':[[k[0], k[1]] for k in sorted(nodes)],
                           'bounds_mm':[min(p[0] for p in xy),max(p[0] for p in xy),
                                        min(p[1] for p in xy),max(p[1] for p in xy)],
                           'max_element_mean_damage':max(avg[k] for k in group),
                           'element_centroids_x_y_damage':centroids})
    components.sort(key=lambda c:c['elements'],reverse=True)
    h=hashlib.sha256()
    with open(odb_path,'rb') as f:
        while True:
            chunk=f.read(4*1024*1024)
            if not chunk: break
            h.update(chunk)
    result={'odb_sha256':h.hexdigest().upper(),'odb_path':odb_path,'step':step_name,
            'frame_index':len(step.frames)-1,'increment_number':frame.incrementNumber,
            'frame_value':frame.frameValue,
            'field':mode,'threshold_element_mean':0.5,'adjacency':'shared edge',
            'nphys_declared':nphys,'visual_elements_with_values':len(avg),
            'max_element_mean_damage':max(avg.values()),'damaged_elements':len(marked),
            'component_count':len(components),'components':components,
            'limitation':'Element-average SDV1 extent; a geometric crack tip or severance is not inferred.'}
    with open(out_path,'w') as f: json.dump(result,f,indent=2)
    print(json.dumps(dict((k,v) for k,v in result.items() if k != 'components')))
finally:
    odb.close()
