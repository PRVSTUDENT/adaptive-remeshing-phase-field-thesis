"""Read the first complete Hold commit from the original lossless UEL snapshot."""
from __future__ import print_function
import json
path='/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive/attempts/n2_solve_1427382.mmaster02/uel_rollback_snapshots.csv'
nodes={}; gps=[]; started=False
with open(path,'r') as f:
    next(f)
    for line in f:
        parts=line.strip().split(',')
        event=parts[0].strip(); step=int(parts[1]); inc=int(parts[2])
        if started and (event != 'LOP2_COMMIT' or step != 1 or inc != 1): break
        if event != 'LOP2_COMMIT' or step != 1 or inc != 1: continue
        started=True
        kind=parts[5].strip(); i1=int(parts[6]); i2=int(parts[7]); vals=[float(v) for v in parts[8:14]]
        if kind == 'NODE':
            if str(i2) in nodes: raise ValueError('duplicate node')
            nodes[str(i2)]=vals
        elif kind == 'GP': gps.append([i1,i2]+vals)
assert len(nodes)==11792 and len(gps)==42410, (len(nodes),len(gps))
print('JSON_BEGIN')
print(json.dumps({'nodes':nodes,'gps':gps},separators=(',',':')))
print('JSON_END')
