"""Stream accepted UEL state snapshots to check irreversible stored histories."""
from __future__ import print_function
import json
path='/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive/attempts/n2_solve_1427382.mmaster02/uel_rollback_snapshots.csv'
prev_n={}; prev_h={}; key=None; nodes={}; gps={}; rows=[]
def finish():
    global prev_n,prev_h,nodes,gps
    if key is None: return
    assert len(nodes)==11792 and len(gps)==42410, (key,len(nodes),len(gps))
    if prev_n:
        assert nodes.keys()==prev_n.keys() and gps.keys()==prev_h.keys()
        nd=min(nodes[n][0]-prev_n[n][0] for n in nodes)
        hd=min(gps[g]-prev_h[g] for g in gps)
        hn=sum(nodes[n][0]-prev_n[n][0] < -1e-7 for n in nodes)
        hh=sum(gps[g]-prev_h[g] < -1e-7 for g in gps)
    else: nd=hd=None; hn=hh=0
    wake=nodes.get(1001610)
    rows.append({'step':key[0],'inc':key[1],'min_damage_delta':nd,'min_history_delta':hd,'damage_violations_1e_7':hn,'history_drops_1e_7':hh,'wake_node':[1001610]+list(wake) if wake else None})
    prev_n,prev_h=nodes,gps; nodes={}; gps={}
with open(path,'r') as f:
    next(f)
    for line in f:
        if not line.startswith('LOP2_COMMIT'): continue
        p=line.split(','); k=(int(p[1]),int(p[2])); kind=p[5].strip()
        if key is not None and k != key: finish()
        key=k
        if kind=='NODE':
            n=int(p[7]); assert n not in nodes; nodes[n]=(float(p[9]),float(p[10]),float(p[13]))
        elif kind=='GP':
            gp=(int(p[6]),int(p[7])); assert gp not in gps; gps[gp]=float(p[9])
        else: raise ValueError(kind)
finish()
assert len(rows)==451 and len({(r['step'],r['inc']) for r in rows})==451
print('JSON_BEGIN'); print(json.dumps({'accepted_commits':len(rows),'rows':rows,'scope':'stored nodal damage and GP history monotonicity only; does not by itself verify max(H_previous, psi_plus) at every increment'},separators=(',',':'))); print('JSON_END')
