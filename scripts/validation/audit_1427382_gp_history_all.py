"""Audit physical GP history law at all commits using ODB float32 U and UEL snapshots."""
from __future__ import print_function
import json
import numpy as np
from odbAccess import openOdb
root='/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive/'
attempt=root+'attempts/n2_solve_1427382.mmaster02/'
z=np.load(root+'gp_history_model_1427382.npz')
nids=z['all_nids']; node_index={int(n):i for i,n in enumerate(nids)}
qids=z['q_eids']; tids=z['t_eids']; q_index={int(e):i for i,e in enumerate(qids)}; t_index={int(e):i for i,e in enumerate(tids)}
qconn=z['q_conn']; tconn=z['t_conn']; qb=z['q_b']; tb=z['t_b']; base=z['u_base']
prevq=z['h_init_q'].copy(); prevt=z['h_init_t'].copy()
odb=openOdb(attempt+'PK_C3_N3_EARLY_R1_INCR_U.odb',readOnly=True)
frames={(1,int(f.incrementNumber)):f for f in odb.steps['Step-1-Hold'].frames if f.incrementNumber>0}
frames.update({(2,int(f.incrementNumber)):f for f in odb.steps['Step-2-Advance'].frames if f.incrementNumber>0})
rows=[]; key=None; hq=np.empty_like(prevq); ht=np.empty_like(prevt); seenq=seent=0
def finish(k,hq,ht,seenq,seent,prevq,prevt):
    assert seenq==len(qids)*4 and seent==len(tids), (k,seenq,seent)
    inc_u=np.zeros_like(base); found=set()
    for val in frames[k].fieldOutputs['U'].values:
        n=int(val.nodeLabel)
        if n in node_index:
            assert n not in found; found.add(n); inc_u[node_index[n],:]=val.data[:2]
    assert len(found)==len(nids)
    u=(base+inc_u).ravel(); uc=np.stack([np.stack([2*qconn[:,a],2*qconn[:,a]+1],axis=1) for a in range(4)],axis=1).reshape(-1,8)
    ue=u[uc]; predq=prevq.copy()
    for g in range(4):
        st=np.einsum('eij,ej->ei',qb[g],ue); tr=np.maximum(st[:,0]+st[:,1],0.0); e12=.5*st[:,2]
        psi=.5*121.15384615384615*tr**2+80.76923076923076*(st[:,0]**2+st[:,1]**2+2*e12**2)
        predq[:,g]=np.maximum(prevq[:,g],psi)
    uc=np.stack([np.stack([2*tconn[:,a],2*tconn[:,a]+1],axis=1) for a in range(3)],axis=1).reshape(-1,6)
    st=np.einsum('eij,ej->ei',tb,u[uc]); tr=np.maximum(st[:,0]+st[:,1],0.0); e12=.5*st[:,2]
    psi=.5*121.15384615384615*tr**2+80.76923076923076*(st[:,0]**2+st[:,1]**2+2*e12**2); predt=np.maximum(prevt,psi)
    dq=np.abs(hq-predq); dt=np.abs(ht-predt); maxabs=max(float(dq.max()),float(dt.max()))
    maxrel=max(float(np.max(dq/np.maximum(np.maximum(np.abs(hq),np.abs(predq)),1e-12))),float(np.max(dt/np.maximum(np.maximum(np.abs(ht),np.abs(predt)),1e-12))))
    return {'step':k[0],'inc':k[1],'max_abs_history_difference':maxabs,'max_relative_history_difference_floor_1e_12':maxrel},hq.copy(),ht.copy()
with open(attempt+'uel_rollback_snapshots.csv','r') as f:
    next(f)
    for line in f:
        if not line.startswith('LOP2_COMMIT'): continue
        p=line.split(','); k=(int(p[1]),int(p[2])); kind=p[5].strip()
        if key is not None and k!=key:
            row,prevq,prevt=finish(key,hq,ht,seenq,seent,prevq,prevt); rows.append(row)
            hq=np.empty_like(prevq); ht=np.empty_like(prevt); seenq=seent=0
        key=k
        if kind!='GP': continue
        e=int(p[6]); g=int(p[7]); h=float(p[9])
        if e in q_index: hq[q_index[e],g-1]=h; seenq+=1
        elif e in t_index: assert g==1; ht[t_index[e]]=h; seent+=1
        else: raise ValueError('unknown GP element')
if key is not None:
    row,prevq,prevt=finish(key,hq,ht,seenq,seent,prevq,prevt); rows.append(row)
odb.close(); assert len(rows)==len(frames)==451
print('JSON_BEGIN'); print(json.dumps({'states':rows,'qualification':'ODB displacement is float32; differences are raw reconstructed discrepancies, not a validated GP-law pass/fail threshold.'},separators=(',',':'))); print('JSON_END')
