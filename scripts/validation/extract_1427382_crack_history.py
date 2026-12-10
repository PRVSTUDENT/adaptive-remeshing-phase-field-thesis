"""Read-only full ODB connected SDV1 trajectory using reconstructed halo IDs."""
from __future__ import print_function
import collections
import json
from odbAccess import openOdb
root='/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive/'
path=root+'attempts/n2_solve_1427382.mmaster02/PK_C3_N3_EARLY_R1_INCR_U.odb'
nodes={}; elems={}; mode=None
with open(root+'PK_C3_N3_EARLY_R1_INCR_U.inp') as f:
    for line in f:
        s=line.strip()
        if not s or s.startswith('**'): continue
        if s.startswith('*'):
            u=s.upper(); mode='nodes' if u=='*NODE' or u.startswith('*NODE,') else ('elems' if u.startswith('*ELEMENT,') and ('TYPE=U11' in u or 'TYPE=U13' in u) else None); continue
        if mode:
            a=[x.strip() for x in s.split(',') if x.strip()]
            if mode=='nodes': nodes[int(a[0])]=(float(a[1]),float(a[2]))
            else: elems[int(a[0])]=tuple(int(x) for x in a[1:])
assert len(elems)==13496
halo=set(json.load(open(root+'halo_reconstructed_1427382.json'))['receiver_element_ids']); assert len(halo)==769
adj=collections.defaultdict(list); seeds=[]
for e,conn in elems.items():
    for n in conn: adj[n].append(e)
    if any(nodes[n][0]<=10.35 and abs(nodes[n][1]-70.0)<=0.6 for n in conn): seeds.append(e)
offset=2*len(elems); odb=openOdb(path,readOnly=True); out=[]; hold_active=None
for step_name in ('Step-1-Hold','Step-2-Advance'):
    for frame in odb.steps[step_name].frames:
        inc=int(frame.incrementNumber)
        if inc<1: continue
        value={}
        for val in frame.fieldOutputs['SDV1'].values:
            e=int(val.elementLabel)-offset
            if e in elems: value[e]=max(value.get(e,-1.0),float(val.data))
        assert len(value)==len(elems)
        active={e for e,d in value.items() if d>=0.5}
        if hold_active is None: hold_active=set(active)
        seen=set(e for e in seeds if e in active); queue=collections.deque(seen)
        while queue:
            for n in elems[queue.popleft()]:
                for e in adj[n]:
                    if e in active and e not in seen: seen.add(e); queue.append(e)
        tip=max(max(nodes[n][0] for n in elems[e]) for e in seen) if seen else None
        new=sorted((seen & halo)-hold_active)
        out.append({'step':step_name,'increment':inc,'frame_value':float(frame.frameValue),'connected_tip_x_mm':tip,'connected_count':len(seen),'new_connected_reconstructed_halo_ids':new})
odb.close(); assert len(out)==451
print('JSON_BEGIN'); print(json.dumps({'halo_status':'RECONSTRUCTED_NOT_INDEPENDENTLY_AUTHENTICATED','states':out},separators=(',',':'))); print('JSON_END')
