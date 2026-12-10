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


# Reviewed fixed-quadratic diagnostic. Diagnostic arrays are NOT physical checkpoints.
path=ev/'increment16_1427568_batch_release.json'; arrays=ev/'increment16_1427568_batch_release_DIAGNOSTIC_ONLY.npz'
out={'status':'RUNNING','pbs_submissions':0,'trace':[],'model_authentication':auth,'donor_u2_mm':donor_u,'target_u2_mm':target,'limits':{'phase_iterations':500,'wall_seconds':1800,'batch_size':128},'warning':'Diagnostic arrays are nonphysical, noncommitted and must never be used as a continuation checkpoint.'}
def save():path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def ahash(a):
 a=np.ascontiguousarray(a);return hashlib.sha256(str(a.dtype).encode()+str(a.shape).encode()+a.tobytes()).hexdigest().upper()
def mh(K):
 h=hashlib.sha256(str(K.shape).encode())
 for a in (K.indptr,K.indices,K.data):h.update(np.ascontiguousarray(a).tobytes())
 return h.hexdigest().upper()
def original(x,g):
 la=-g;zv=x+la;fixed=np.abs(upper-lower)<=1e-14
 return np.where(fixed,lower-x,np.where(zv<lower,lower-x,np.where(zv>upper,upper-x,la)))
def distribution(phi,ws):
 a=np.abs(phi);return {'max':float(a.max()),'count_ge_1e_12':int(np.sum(a>=1e-12)),'quantiles':{str(k):float(np.quantile(a,k)) for k in (0.,0.5,0.9,0.99,1.)},'groups':{str(k):{'count':int(np.sum(ws==k)),'violations':int(np.sum((ws==k)&(a>=1e-12))),'max':float(np.max(a[ws==k])) if np.any(ws==k) else 0.} for k in range(4)}}
def objective(x):
 q=x-base;return float(.5*q@(K@q)+g0@q)
def store_arrays(tag,x,g,ws):
 phi=original(x,g);alt=x-np.clip(x-g,lower,upper)
 return {tag+'_phase_index':np.arange(len(x)),tag+'_node':np.asarray(nids)[pidx],tag+'_lower':lower,tag+'_upper':upper,tag+'_damage':x.copy(),tag+'_gradient':g.copy(),tag+'_multiplier':-g.copy(),tag+'_uel_phi':phi,tag+'_box_residual':alt,tag+'_working_set':ws.copy()}
try:
 projected=np.clip(d[pidx],lower,upper);out['initial_projection_max_abs']=float(np.max(np.abs(projected-d[pidx])));d[pidx]=projected
 _,J,ru,rd,_=assemble(u,d,lam);du=spla.spsolve(J[:nf,:nf],-ru[free]);u.ravel()[free]+=du
 _,J,ru,rd,_=assemble(u,d,lam);mech=float(np.max(np.abs(ru[free])));out['mechanical_residual_inf']=mech
 if not np.isfinite(mech) or mech>=1e-12:raise RuntimeError('mechanical residual gate')
 K=J[nf:nf+npd,nf:nf+npd].tocsr();K.sort_indices();base=d[pidx].copy();g0=rd-lam[pidx]
 ident={'matrix':mh(K),'base':ahash(base),'gradient':ahash(g0),'lower':ahash(lower),'upper':ahash(upper)}
 expected={'matrix':'71FE51542D0443147E848DF81FCCD82C53B1A6302E93F0BE9A7D316E9BF7DC84','base':'D4D08D2558DBFF7CDE0CC84A5DD66097B92B8A4B41E6DF1F110E7608419D26CB','gradient':'5F0C846035869E4EF1F4B684850647F8C90DA42F702F327BCEBA0F9411816CEB','lower':'D4D08D2558DBFF7CDE0CC84A5DD66097B92B8A4B41E6DF1F110E7608419D26CB','upper':'E69FCB7EA2075045C6082F7FEA7EC77BAAD3E76CC5CE039CD2DD9A29C7ABCC5F'}
 out['initial_identities']=ident
 if ident!=expected:raise RuntimeError('fixed quadratic identity mismatch')
 fixed=np.abs(upper-lower)<=1e-14
 if int(fixed.sum())!=43:raise RuntimeError('near-equality count mismatch')
 x=base.copy();x[fixed]=lower[fixed];ws=np.zeros(len(x),dtype=np.int8);ws[x==lower]=1;ws[x==upper]=2;ws[fixed]=3
 g=g0+K@(x-base);data=store_arrays('initial',x,g,ws);out['initial_distribution']=distribution(original(x,g),ws);out['fixed_count']=int(fixed.sum());seen=set();status='ITERATION_LIMIT';nodes=np.asarray(nids)[pidx]
 for it in range(1,501):
  if time.monotonic()-start>=1800:status='WALL_LIMIT';break
  if np.any(~np.isfinite(x)) or np.any(x<lower) or np.any(x>upper) or np.any(x[fixed]!=lower[fixed]):status='FEASIBILITY_OR_NONFINITE';break
  q=x-base;g=g0+K@q;phi=original(x,g);alt=x-np.clip(x-g,lower,upper);fr=np.flatnonzero(ws==0);norm=float(np.max(np.abs(phi)));row={'iteration':it,'uel_phi_inf':norm,'box_inf':float(np.max(np.abs(alt))),'restricted_gradient_inf':float(np.max(np.abs(g[fr]))) if len(fr) else 0.,'free_count':int(len(fr)),'distribution':distribution(phi,ws),'objective':objective(x)};out['trace'].append(row)
  if norm<1e-12:status='PHASE_PASS_PENDING_REASSEMBLY';break
  key=(hashlib.sha256(ws.tobytes()).digest(),hashlib.sha256(x.tobytes()).digest())
  if key in seen:status='RECURRENT_CYCLE';break
  seen.add(key)
  if row['restricted_gradient_inf']<1e-14:
   bad=np.flatnonzero((((ws==1)&(g<0))|((ws==2)&(g>0)))&(np.abs(phi)>=1e-12));order=np.lexsort((nodes[bad],-np.abs(phi[bad])));release=bad[order[:128]]
   row['event']='RELEASE';row['released']=[{'node':int(nodes[i]),'index':int(i),'phi':float(phi[i]),'gradient':float(g[i]),'lower_slack':float(x[i]-lower[i]),'upper_slack':float(upper[i]-x[i]),'previous_set':int(ws[i])} for i in release]
   if not len(release):status='NO_RELEASABLE_VIOLATION';break
   ws[release]=0;continue
  if not len(fr):status='NO_FREE_DOF';break
  A=K[fr,:][:,fr].tocsr();p=np.zeros_like(x);p[fr]=spla.spsolve(A,-g[fr]);row['linear_residual_inf']=float(np.max(np.abs(A@p[fr]+g[fr])));row['directional_derivative']=float(g@p)
  if np.any(~np.isfinite(p)) or row['directional_derivative']>0:status='INVALID_DIRECTION';break
  ratio=np.full(len(x),np.inf);pos=p>0;neg=p<0;ratio[pos]=(upper[pos]-x[pos])/p[pos];ratio[neg]=(lower[neg]-x[neg])/p[neg];alpha=min(1.,float(np.min(ratio)));row['step_length']=alpha
  if not np.isfinite(alpha) or alpha<0:status='INVALID_STEP';break
  hits=np.flatnonzero((ratio==alpha)&(ratio<=1));raw=x+alpha*p;new=np.clip(raw,lower,upper);cor=new-raw;changed=np.flatnonzero(cor!=0);allow=4*np.maximum(np.abs(np.spacing(raw)),np.maximum(np.abs(np.spacing(lower)),np.abs(np.spacing(upper))))
  row['clipping']=[{'node':int(nodes[i]),'raw':float(raw[i]),'corrected':float(new[i]),'delta':float(cor[i]),'allowance':float(allow[i])} for i in changed];row['clip_max_abs']=float(np.max(np.abs(cor)));row['blockers']=[{'node':int(nodes[i]),'index':int(i),'bound':'lower' if p[i]<0 else 'upper','before_snap':float(new[i]),'snap':float(lower[i] if p[i]<0 else upper[i])} for i in hits]
  if np.any(np.abs(cor)>allow):status='CLIPPING_EXCEEDS_ULP_GUARD';break
  new[hits[p[hits]<0]]=lower[hits[p[hits]<0]];new[hits[p[hits]>0]]=upper[hits[p[hits]>0]];step=new-x;row['actual_update_inf']=float(np.max(np.abs(step)));delta=float(g@step+.5*step@(K@step));allow_obj=float(64*np.finfo(float).eps*(np.sum(np.abs(g*step))+.5*np.sum(np.abs(step*(K@step)))+np.finfo(float).tiny));row['delta_q_independent']=delta;row['delta_q_allowance']=allow_obj;row['objective_after']=objective(new);row['event']='ACTIVATE' if len(hits) else 'STEP'
  if delta>allow_obj:status='OBJECTIVE_INCREASE';break
  ws[hits[p[hits]<0]]=1;ws[hits[p[hits]>0]]=2
  if row['actual_update_inf']==0 and not len(hits):status='ARITHMETIC_STAGNATION';break
  x=new
  if it%10==0:save();print('iteration',it,'phi',norm,flush=True)
 g=g0+K@(x-base);ph=original(x,g);out['final_distribution']=distribution(ph,ws);out['final_identities']={'matrix':mh(K),'base':ahash(base),'gradient':ahash(g0),'lower':ahash(lower),'upper':ahash(upper)};out['unchanged_inputs']=bool(out['final_identities']==ident and np.array_equal(lb,lb0) and np.array_equal(hq,hq0) and np.array_equal(ht,ht0));out['final_feasible']=bool(np.all(x>=lower) and np.all(x<=upper) and np.all(x[fixed]==lower[fixed]));data.update(store_arrays('final',x,g,ws));np.savez_compressed(arrays,**data)
 if not out['unchanged_inputs'] or not out['final_feasible']:status='IDENTITY_OR_FEASIBILITY_FAILURE'
 if status=='PHASE_PASS_PENDING_REASSEMBLY':
  d[pidx]=x;lam[pidx]=-g;_,_,ru2,rd2,ph2=assemble(u,d,lam);out['reassembled_stationarity_inf']=float(np.max(np.abs(rd2[pidx] if len(rd2)==len(nids) else rd2)));out['reassembled_projection_inf']=float(np.max(np.abs(ph2)));status='PHASE_PASS' if out['reassembled_stationarity_inf']<1e-12 and out['reassembled_projection_inf']<1e-12 else 'REASSEMBLY_AUDIT_FAILED'
 out['status']=status;out['iterations']=len(out['trace']);out['physical_candidate_exported']=False;out['extended_precision']='numpy.longdouble is float64 on this platform; no genuine extended precision';out['elapsed_seconds']=time.monotonic()-start
except Exception as e:out['status']='EXCEPTION';out['error']=repr(e);out['elapsed_seconds']=time.monotonic()-start
finally:save();print('RESULT',out['status'],out.get('final_distribution'),flush=True)
