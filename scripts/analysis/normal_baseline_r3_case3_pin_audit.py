"""Check support sets are precisely the two corresponding polygon boundary loops."""
from collections import Counter, defaultdict
from pathlib import Path
import json, math, sys
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'results/validation/cross_benchmark_resolution_v2'))
import audit_p0_c1_donor_v4_six_gates as reader
path=ROOT/'models/pandey_kumar_mode1/normal_baseline_20261217/mesh_rebuild/case3_source/PK_COST_CASE3_NORMAL.inp'
m=reader.parse_case1_inp_mesh(path)
edges=Counter(tuple(sorted((a,b))) for c in list(m['quads'].values())+list(m['tris'].values()) for a,b in zip(c,c[1:]+c[:1]))
graph=defaultdict(set)
for (a,b),n in edges.items():
    if n==1: graph[a].add(b); graph[b].add(a)
assert all(len(v)==2 for v in graph.values())
loops=[]; seen=set()
for n in graph:
    if n in seen: continue
    todo=[n]; loop=set()
    while todo:
        v=todo.pop()
        if v in loop: continue
        loop.add(v); todo.extend(graph[v]-loop)
    loops.append(loop); seen.update(loop)
sets={}; active=None
for raw in path.open():
    s=raw.strip()
    if s.upper().startswith('*NSET, NSET=N_LOWER_HOLE'): active='lower'; sets[active]=set(); continue
    if s.upper().startswith('*NSET, NSET=N_UPPER_HOLE'): active='upper'; sets[active]=set(); continue
    if s.startswith('*'): active=None
    elif active and s: sets[active].update(int(x.strip()) for x in s.split(',') if x.strip())
result={}
for name,center in [('lower',(20,20)),('upper',(20,100))]:
    best=min(loops,key=lambda v:abs(sum(m['nodes'][n][0] for n in v)/len(v)-center[0])+abs(sum(m['nodes'][n][1] for n in v)/len(v)-center[1]))
    result[name]={'set_nodes':len(sets[name]),'boundary_loop_nodes':len(best),'missing':len(best-sets[name]),'extra':len(sets[name]-best)}
assert all(v['missing']==0 and v['extra']==0 for v in result.values()),result
result['status']='PASS'; result['scope']='Every node of each Method C hole polygon loop selected; no interior nodes in pin sets.'
(ROOT/'project_coordination/NORMAL_BASELINES_R3_CASE3R_PIN_AUDIT_20261217.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result))
