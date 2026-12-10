"""One reviewed KKT-driven feasible same-target block diagnostic."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import hashlib,json,time
from pathlib import Path
import numpy as np
import scipy.sparse.linalg as spla
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa

start=time.monotonic(); ev=Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve')
old=Path(v.INP_PATH); r1=Path('models/pandey_kumar_mode1/312_method_c_case3_n2_n3_hpc/n3_early_r1_dc_ext/r1/PK_C3_N3_EARLY_R1_INCR_U_DC_EXT_R1.inp')
uel=r1.parent/'f42_mixed_uel_v3_r2_incr_u.for'; donor=ev/'dc_ext_r1_step3_terminal_state_prebound.npz'
prior=json.loads((ev/'production_1427568_prebound_scientific_audit.json').read_text()); expected=prior['exported_donors']['terminal_state'][1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest().upper()
assert sha(r1)=='49AF2689484329082A5E3569782D2814B3A89AA6A6BA73661DE39A864A6D7FBC'
assert sha(uel)=='244B5A2C57F6877CF2E21848769F2A83C35E60D7E1D9727E937D1F5DE0FED696'
assert sha(donor)==expected and prior['all_increments_seven_residual_pass'] and prior['all_rollbacks_pass']
auth=json.loads((ev/'increment16_1427568_feasible_blocks.json').read_text())['model_authentication']
assert auth['r1_sha256']==sha(r1) and auth['uel_sha256']==sha(uel) and auth['donor_sha256']==expected
assert auth['unit_projection_penalty']==1.0 and auth['production_commit_feasibility_tolerance']==1e-7
assert auth['upper_bound_count']==11792 and auth['upper_bound_min']==auth['upper_bound_max']==1.0
m=v.sl.parse_case3_mesh_and_sets_from_inp(r1)
nodes,quads,tris,nsets=m['nodes'],m['quads'],m['tris'],m['nsets'];mod=v.pr.build_sparse_model(nodes,quads,tris,nsets,v.pr.PROPS_MAT);nids,ix,pidx=mod['all_nids'],mod['nid_to_idx'],mod['phase_idx']
z=np.load(donor);assert np.array_equal(nids,z['all_nids']) and np.array_equal(mod['q_eids'],z['q_eids']) and np.array_equal(mod['t_eids'],z['t_eids'])
u=z['u'].copy();d=z['d'].copy();lam=z['lam'].copy();lb=z['lb'].copy();hq=z['hq'].copy();ht=z['ht'].copy();d0=d.copy()
assert hq.shape==(len(mod['q_eids']),4) and ht.shape==(len(mod['t_eids']),)
upper=np.ones(len(pidx));lower=lb[pidx].copy();assert np.all(lower<=upper) and len(upper)==auth['upper_bound_count']
lb0=lb.copy();hq0=hq.copy();ht0=ht.copy();donor_u=float(z['u2_total_mm']);target=donor_u+0.005e-8
fixed=set()
for s in ('N_LOWER_HOLE','N_UPPER_HOLE','N_RP'):
    for n in nsets[s]:fixed.update((2*ix[n],2*ix[n]+1))
free=np.array([k for k in range(2*len(nids)) if k not in fixed],dtype=np.int64);nf=len(free);npd=len(pidx)
for n in nsets['N_UPPER_HOLE']:u[ix[n],1]=target
u[ix[int(nsets['N_RP'][0])],1]=target
def assemble(uu,dd,ll):return gf._assemble_monolithic(mod,uu,dd,ll,lb,hq,ht,free,pidx,include_kdu=False)
def phi(dp,lp):
    fix=np.abs(upper-lower)<=1e-14;zv=dp+lp;lo=(~fix)&(zv<lower);hi=(~fix)&(~lo)&(zv>upper)
    return np.where(fix|lo,lower-dp,np.where(hi,upper-dp,lp))
def branches(dp,lp):
    fix=np.abs(upper-lower)<=1e-14;zv=dp+lp;return np.where(fix,0,np.where(zv<lower,1,np.where(zv>upper,2,3)))

# A distinct, single phase-only experiment. No coupled sweeps or state export.
path=ev/'increment16_1427568_working_set.json'
out={'status':'RUNNING','pbs_submissions':0,'model_authentication':auth,'donor_u2_mm':donor_u,'target_u2_mm':target,'trace':[], 'method':'exact-bound working sets and wrong-sign multiplier release; fixed original phase quadratic'}
def save(): path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def ahash(a):
    a=np.ascontiguousarray(a)
    return hashlib.sha256(str(a.dtype).encode()+str(a.shape).encode()+a.tobytes()).hexdigest().upper()
def mh(K):
    h=hashlib.sha256(str(K.shape).encode())
    for a in (K.indptr,K.indices,K.data):h.update(np.ascontiguousarray(a).tobytes())
    return h.hexdigest().upper()
def dof(i,x,g,ws):
    return {'index':int(i),'node':int(nids[pidx[i]]),'damage':float(x[i]),'lower':float(lower[i]),'upper':float(upper[i]),'lower_slack':float(x[i]-lower[i]),'upper_slack':float(upper[i]-x[i]),'gradient':float(g[i]),'working_set':int(ws[i]),'forced_member':bool(ws[i] in (1,2)),'machine_spacing':float(abs(np.spacing(x[i])))}
try:
    projected=np.clip(d[pidx],lower,upper);out['initial_projection_max_abs']=float(np.max(np.abs(projected-d[pidx])));d[pidx]=projected
    _,J,ru,rd,_=assemble(u,d,lam)
    du=spla.spsolve(J[:nf,:nf],-ru[free]);u.ravel()[free]+=du
    _,J,ru,rd,_=assemble(u,d,lam)
    mech=float(np.max(np.abs(ru[free])));out['mechanical_residual_inf']=mech
    if not np.isfinite(mech) or mech>=1e-12: raise RuntimeError('mechanical residual gate failed')
    K=J[nf:nf+npd,nf:nf+npd].tocsr();K.sort_indices();base=d[pidx].copy();g0=rd-lam[pidx]
    out['identities']={'matrix_csr_sha256':mh(K),'base_sha256':ahash(base),'gradient_sha256':ahash(g0),'lower_sha256':ahash(lower),'upper_sha256':ahash(upper),'hash_format':'SHA256 dtype+shape+bytes; matrix shape+CSR indptr+indices+data'}
    out['matrix_asymmetry_max']=float(np.max(np.abs((K-K.T).data))) if (K-K.T).nnz else 0.
    try:
        lmin=float(spla.eigsh(K,k=1,which='SA',return_eigenvectors=False,tol=1e-3,maxiter=3000)[0]);lmax=float(spla.eigsh(K,k=1,which='LA',return_eigenvectors=False,tol=1e-3,maxiter=3000)[0]);out['spectrum']={'lambda_min':lmin,'lambda_max':lmax,'condition_estimate':lmax/lmin}
    except Exception as e: out['spectrum']={'status':'UNAVAILABLE','error':repr(e)}
    x=base.copy(); ws=np.zeros(len(x),dtype=np.int8);ws[x==lower]=1;ws[x==upper]=2;ws[lower==upper]=3;x[ws==3]=lower[ws==3]
    seen=set();phase_status='ITERATION_LIMIT';events=[]
    for it in range(1,501):
        if time.monotonic()-start>=1800:phase_status='WALL_LIMIT';break
        if np.any(~np.isfinite(x)) or np.any(x<lower) or np.any(x>upper):phase_status='NONFINITE_OR_INFEASIBLE';break
        q=x-base;g=g0+K@q;res=x-np.clip(x-g,lower,upper);worst=int(np.argmax(np.abs(res)));fr=np.flatnonzero(ws==0)
        row={'iteration':it,'kkt_inf':float(np.max(np.abs(res))),'worst':dof(worst,x,g,ws),'objective':float(.5*q@(K@q)+g0@q),'restricted_gradient_inf':float(np.max(np.abs(g[fr]))) if len(fr) else 0.,'lower_working_set':int(np.sum(ws==1)),'upper_working_set':int(np.sum(ws==2)),'equality_set':int(np.sum(ws==3)),'free_count':int(len(fr))}
        out['trace'].append(row)
        if row['kkt_inf']<1e-12:phase_status='PHASE_KKT_PASS';break
        key=(hashlib.sha256(ws.tobytes()).digest(),hashlib.sha256(x.tobytes()).digest())
        if key in seen:phase_status='RECURRENT_WORKING_SET_CYCLE';break
        seen.add(key)
        # Restricted stationarity is a release trigger, not an acceptance criterion.
        wrong=np.flatnonzero(((ws==1)&(g<0))|((ws==2)&(g>0)))
        if row['restricted_gradient_inf']<1e-14 and len(wrong):
            mag=np.abs(g[wrong]);best=wrong[mag==np.max(mag)];i=int(best[np.argmin(np.asarray(nids)[pidx[best]])]);row['event']='RELEASE';row['released']=dof(i,x,g,ws);ws[i]=0;continue
        if not len(fr):phase_status='NO_FREE_DOF';break
        A=K[fr,:][:,fr].tocsr();p=np.zeros_like(x);p[fr]=spla.spsolve(A,-g[fr]);row['restricted_linear_residual_inf']=float(np.max(np.abs(A@p[fr]+g[fr])))
        if np.any(~np.isfinite(p)):phase_status='NONFINITE_DIRECTION';break
        ratios=np.full(len(x),np.inf);pos=p>0;neg=p<0;ratios[pos]=(upper[pos]-x[pos])/p[pos];ratios[neg]=(lower[neg]-x[neg])/p[neg]
        alpha=min(1.,float(np.min(ratios)));row['step_length']=alpha
        if alpha<0:phase_status='NEGATIVE_STEP';break
        hits=np.flatnonzero((ratios==alpha)&(ratios<=1.))
        new=x+alpha*p
        # Correct only roundoff at bounds; actual blocking indices are snapped exactly.
        new=np.minimum(upper,np.maximum(lower,new));new[hits[p[hits]<0]]=lower[hits[p[hits]<0]];new[hits[p[hits]>0]]=upper[hits[p[hits]>0]]
        row['actual_update_inf']=float(np.max(np.abs(new-x)));row['blocking_nodes']=[int(nids[pidx[i]]) for i in hits];row['event']='ACTIVATE' if len(hits) else 'STEP'
        ws[hits[p[hits]<0]]=1;ws[hits[p[hits]>0]]=2
        if row['actual_update_inf']==0 and not len(hits):
            if len(wrong):
                mag=np.abs(g[wrong]);best=wrong[mag==np.max(mag)];i=int(best[np.argmin(np.asarray(nids)[pidx[best]])]);row['event']='RELEASE_ON_STAGNATION';row['released']=dof(i,x,g,ws);ws[i]=0;continue
            phase_status='ARITHMETIC_STAGNATION';break
        x=new
        if it%20==0:save();print('iteration',it,'KKT',row['kkt_inf'],flush=True)
    q=x-base;g=g0+K@q;res=x-np.clip(x-g,lower,upper);worst=int(np.argmax(np.abs(res)));kr=K.getrow(worst)
    ld=np.longdouble;gext=ld(g0[worst])+np.sum(kr.data.astype(ld)*q[kr.indices].astype(ld),dtype=ld)
    lower_bad=np.maximum(-g[ws==1],0);upper_bad=np.maximum(g[ws==2],0);free_bad=np.abs(g[ws==0])
    out.update(status=phase_status,final_kkt_inf=float(np.max(np.abs(res))),final_worst=dof(worst,x,g,ws),componentwise={'lower_wrong_sign_max':float(np.max(lower_bad)) if len(lower_bad) else 0.,'upper_wrong_sign_max':float(np.max(upper_bad)) if len(upper_bad) else 0.,'free_gradient_max':float(np.max(free_bad)) if len(free_bad) else 0.,'min_lower_slack':float(np.min(x-lower)),'min_upper_slack':float(np.min(upper-x))},worst_row_extended={'dtype':str(np.dtype(ld)),'gradient_float':float(g[worst]),'gradient_extended_string':str(gext),'note':'platform longdouble may have no additional precision'},iterations=len(out['trace']))
    out['history_unchanged']=bool(np.array_equal(hq,hq0) and np.array_equal(ht,ht0) and np.array_equal(lb,lb0));out['final_spectrum']=out.get('spectrum');out['physical_candidate_exported']=False
except Exception as e:
    out['status']='EXCEPTION';out['error']=repr(e)
finally:
    out['elapsed_seconds']=time.monotonic()-start;save();print('RESULT',out['status'],out.get('final_kkt_inf'),flush=True)
