"""Stream exact UEL rollback snapshots; compare paired trial/committed arrays."""
from __future__ import print_function
import json
path='/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive/attempts/n2_solve_1427382.mmaster02/uel_rollback_snapshots.csv'
before={}; pairs={}; bad=[]; maxima={'trial_restore':0.0,'committed_change':0.0}; counts={}; current=None
with open(path,'r') as f:
    next(f)
    for line in f:
        if not (line.startswith('LOP1_BEFORE_RESTORE') or line.startswith('LOP1_AFTER_RESTORE')): continue
        p=line.split(','); event=p[0]; pair=(int(p[1]),int(p[2]),int(p[3]),int(p[4])); kind=p[5].strip(); idx=(kind,int(p[6]),int(p[7])); x=[float(v) for v in p[8:14]]
        if event=='LOP1_BEFORE_RESTORE':
            if idx in before.get(pair,{}): raise ValueError('duplicate before')
            before.setdefault(pair,{})[idx]=x
        else:
            if pair not in before or idx not in before[pair]: raise ValueError('unpaired restore')
            b=before[pair].pop(idx)
            if kind=='NODE':
                restore=max(abs(x[0]-b[1]),abs(x[4]-b[5]))
                stable=max(abs(x[i]-b[i]) for i in (1,2,3,5))
            elif kind=='GP':
                restore=max(abs(x[0]-b[1]),abs(x[2]-b[3]))
                stable=max(abs(x[i]-b[i]) for i in (1,3))
            else: raise ValueError('unknown kind')
            maxima['trial_restore']=max(maxima['trial_restore'],restore); maxima['committed_change']=max(maxima['committed_change'],stable)
            key=str(pair); counts[key]=counts.get(key,0)+1
            if restore>0 or stable>0: bad.append([pair,idx,restore,stable])
            pairs[key]=True
assert len(pairs)==35 and all(not x for x in before.values()), (len(pairs),[len(x) for x in before.values() if x])
result={'pairs':len(pairs),'records_per_pair':counts,'max_abs_difference':maxima,'nonzero_mismatches':len(bad),'first_mismatches':bad[:10], 'scope':'Dumped node d/lambda/lower/upper and GP history/phase trial/committed only; other shared arrays are not serialized by this snapshot.'}
print('JSON_BEGIN'); print(json.dumps(result,sort_keys=True)); print('JSON_END')
