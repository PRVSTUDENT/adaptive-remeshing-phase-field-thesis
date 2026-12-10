"""Stream full-precision ASCII FIL and committed GP history; no solver execution."""
from __future__ import print_function
import json
import sys
import numpy as np
root='/scratchtemp/pr21vyci/runs/mode1_312_case3_n3_early_r1_adaptive/'
attempt=root+'attempts/n2_solve_1427382.mmaster02/'
z=np.load(root+'gp_history_model_1427382.npz'); nids=z['all_nids']; ni={int(n):i for i,n in enumerate(nids)}
qids=z['q_eids']; tids=z['t_eids']; qi={int(e):i for i,e in enumerate(qids)}; ti={int(e):i for i,e in enumerate(tids)}
qc=z['q_conn']; tc=z['t_conn']; qb=z['q_b']; tb=z['t_b']; base=z['u_base']; prevq=z['h_init_q'].copy(); prevt=z['h_init_t'].copy()
def read_int(s,p):
    w=int(s[p+1:p+3]); return int(s[p+3:p+3+w]),p+3+w
def records(path):
    with open(path,'r') as f:
        buf=''
        while True:
            chunk=f.read(4*1024*1024)
            if not chunk: break
            parts=(buf+chunk.replace('\n','').replace('\r','')).split('*'); buf=parts.pop()
            for record in parts:
                if record: yield record
        if buf: yield buf
def fil_states(path):
    key=None; u=None; lpf=None; seen=set()
    for rec in records(path):
        if not rec.startswith('I'): continue
        try:
            _,p=read_int(rec,0)
            if p>=len(rec) or rec[p]!='I': continue
            code,p=read_int(rec,p)
        except (ValueError,IndexError): continue
        if code not in (2000,101): continue
        ints=[]; floats=[]
        while p<len(rec):
            c=rec[p]
            if c=='I': x,p=read_int(rec,p); ints.append(x)
            elif c=='D': floats.append(float(rec[p+1:p+23].replace('D','E').replace('d','E'))); p+=23
            elif c=='A': p+=9
            else: p+=1
        if code==2000:
            if key is not None: yield key,u,lpf,len(seen)
            assert len(ints)>=3 and len(floats)>=5
            key=(ints[1],ints[2]); lpf=floats[4]; u=np.zeros_like(base); seen=set()
        elif key is not None and ints and ints[0] in ni:
            assert len(floats)>=2 and ints[0] not in seen, (key,ints[0])
            seen.add(ints[0]); u[ni[ints[0]],:]=floats[:2]
    if key is not None: yield key,u,lpf,len(seen)
def snapshot_states(path):
    key=None; hq=np.empty_like(prevq); ht=np.empty_like(prevt); cq=ct=0
    with open(path,'r') as f:
        next(f)
        for line in f:
            if not line.startswith('LOP2_COMMIT'): continue
            p=line.split(','); k=(int(p[1]),int(p[2])); kind=p[5].strip()
            if key is not None and key!=k:
                assert cq==len(qids)*4 and ct==len(tids); yield key,hq,ht
                hq=np.empty_like(prevq); ht=np.empty_like(prevt); cq=ct=0
            key=k
            if kind!='GP': continue
            e=int(p[6]); g=int(p[7]); h=float(p[9])
            if e in qi: hq[qi[e],g-1]=h; cq+=1
            elif e in ti: assert g==1; ht[ti[e]]=h; ct+=1
            else: raise ValueError('unknown GP')
    if key is not None:
        assert cq==len(qids)*4 and ct==len(tids); yield key,hq,ht
if len(sys.argv)>1 and sys.argv[-1]=='selected':
    selected={}
    for key,u,lpf,count in fil_states(attempt+'PK_C3_N3_EARLY_R1_INCR_U.fil'):
        if key[0]==2 and key[1] in (47,48,49,355,356):
            assert count==len(nids)
            selected[str(key[1])]={'u_inc':u.tolist(),'lpf':lpf}
        if key[0]==2 and key[1]>=356: break
    assert len(selected)==5
    print('JSON_BEGIN'); print(json.dumps({'nids':[int(n) for n in nids],'states':selected},separators=(',',':'))); print('JSON_END'); sys.exit(0)
rows=[]; snap=snapshot_states(attempt+'uel_rollback_snapshots.csv')
for key,inc_u,lpf,count in fil_states(attempt+'PK_C3_N3_EARLY_R1_INCR_U.fil'):
    sk,hq,ht=next(snap); assert key==sk, (key,sk); assert count==len(nids), (key,count,len(nids))
    u=(base+inc_u).ravel(); uc=np.stack([np.stack([2*qc[:,a],2*qc[:,a]+1],axis=1) for a in range(4)],axis=1).reshape(-1,8); ue=u[uc]; predq=prevq.copy()
    for g in range(4):
        st=np.einsum('eij,ej->ei',qb[g],ue); tr=np.maximum(st[:,0]+st[:,1],0.0); e12=.5*st[:,2]
        psi=.5*121.15384615384615*tr**2+80.76923076923076*(st[:,0]**2+st[:,1]**2+2*e12**2); predq[:,g]=np.maximum(prevq[:,g],psi)
    uc=np.stack([np.stack([2*tc[:,a],2*tc[:,a]+1],axis=1) for a in range(3)],axis=1).reshape(-1,6); st=np.einsum('eij,ej->ei',tb,u[uc]); tr=np.maximum(st[:,0]+st[:,1],0.0); e12=.5*st[:,2]
    psi=.5*121.15384615384615*tr**2+80.76923076923076*(st[:,0]**2+st[:,1]**2+2*e12**2); predt=np.maximum(prevt,psi)
    dq=np.abs(hq-predq); dt=np.abs(ht-predt)
    rows.append({'step':key[0],'inc':key[1],'max_abs_history_difference':max(float(dq.max()),float(dt.max())),'lpf_fil':lpf,'rp_u2_increment_mm':float(inc_u[ni[999999],1])})
    prevq,prevt=hq,ht
assert len(rows)==451, len(rows)
try: next(snap); raise ValueError('extra committed state')
except StopIteration: pass
print('JSON_BEGIN'); print(json.dumps({'states':rows,'qualification':'FIL D22.15 printed nodal displacement paired chronologically with lossless UEL committed history; exact parser and source artifacts should be independently reviewed.'},separators=(',',':'))); print('JSON_END')
