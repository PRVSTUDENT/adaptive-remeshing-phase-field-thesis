"""Extract exact committed arrays on both sides of the Riks turning point."""
from __future__ import print_function
import json
import sys
path='/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive/attempts/n2_solve_1427382.mmaster02/uel_rollback_snapshots.csv'
targets=(355,356) if len(sys.argv)>1 and sys.argv[-1]=='worst' else (47,48,49)
data={str(k):{'nodes':{},'gps':[]} for k in targets}
with open(path,'r') as f:
    next(f)
    for line in f:
        if not line.startswith('LOP2_COMMIT'): continue
        p=line.split(','); step=int(p[1]); inc=int(p[2])
        if step==2 and inc>max(targets): break
        if step!=2 or inc not in targets: continue
        target=data[str(inc)]; kind=p[5].strip(); i1=int(p[6]); i2=int(p[7]); vals=[float(v) for v in p[8:14]]
        if kind=='NODE':
            if str(i2) in target['nodes']: raise ValueError('duplicate node')
            target['nodes'][str(i2)]=vals
        elif kind=='GP': target['gps'].append([i1,i2]+vals)
for inc,x in data.items(): assert len(x['nodes'])==11792 and len(x['gps'])==42410, (inc,len(x['nodes']),len(x['gps']))
print('JSON_BEGIN'); print(json.dumps(data,separators=(',',':'))); print('JSON_END')
