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
path=ev/'increment16_1427568_kkt_blocks.json'
out={'status':'RUNNING','pbs_submissions':0,'model_authentication':auth,'donor_u2_mm':donor_u,'target_u2_mm':target,'sweeps':[],'phase_method':'sparse feasible active-set quadratic solver; original unscaled projected KKT < 1e-12; no trial-history accumulation','max_sweeps':200,'max_phase_iterations':500}
def save():path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def solve_phase_qp(K,base,g0):
    # Feasible active-set Newton for an SPD quadratic; acceptance is based
    # exclusively on the unscaled original projection residual.
    if not np.all(np.isfinite(K.data)) or not np.all(np.isfinite(g0)):return base,{'status':'FAIL_NONFINITE_MATRIX','iterations':[]}
    asym=K-K.T;asym_max=float(np.max(np.abs(asym.data))) if asym.nnz else 0.
    if asym_max>1e-12:return base,{'status':'FAIL_MATRIX_ASYMMETRY','asymmetry_inf':asym_max,'iterations':[]}
    try: smallest=float(spla.eigsh(K,k=1,which='SA',return_eigenvectors=False,tol=1e-3,maxiter=3000)[0])
    except Exception as exc:return base,{'status':'FAIL_SPD_VERIFICATION','error':repr(exc),'asymmetry_inf':asym_max,'iterations':[]}
    if smallest<=0:return base,{'status':'FAIL_NONPOSITIVE_PHASE_MATRIX','min_eigenvalue_estimate':smallest,'iterations':[]}
    x=base.copy();fixed_eq=np.abs(upper-lower)<=1e-14;x[fixed_eq]=lower[fixed_eq];prev_active=None;forced=np.zeros(len(x),dtype=bool)
    info={'status':'RUNNING','asymmetry_inf':asym_max,'min_eigenvalue_estimate':smallest,'initial_objective':0.,'initial_gradient_inf':float(np.max(np.abs(g0))),'iterations':[]}
    for it in range(1,501):
        if time.monotonic()-start>7100:info['status']='FAIL_TWO_HOUR_LIMIT';break
        q=x-base;g=g0+K@q;lambda_q=-g;kkt=float(np.max(np.abs(phi(x,lambda_q))))
        lower_active=(~fixed_eq)&(x<=lower+1e-14)&(g>=0);upper_active=(~fixed_eq)&(x>=upper-1e-14)&(g<=0)
        active=fixed_eq|lower_active|upper_active|forced;free_phase=np.flatnonzero(~active)
        row={'iteration':it,'objective':float(.5*q@(K@q)+g0@q),'gradient_inf':float(np.max(np.abs(g))),'projection_kkt_inf':kkt,'lower_active':int(lower_active.sum()),'upper_active':int(upper_active.sum()),'fixed':int(fixed_eq.sum()),'active_changes':0 if prev_active is None else int(np.sum(active!=prev_active)),'min_lower_slack':float(np.min(x-lower)),'max_upper_violation':float(np.max(x-upper))};info['iterations'].append(row);prev_active=active.copy()
        if kkt<1e-12:info['status']='CONVERGED';break
        if len(free_phase)==0:info['status']='FAIL_NO_FREE_VARIABLES';break
        direction=np.zeros_like(x);Kff=K[free_phase,:][:,free_phase].tocsr();direction[free_phase]=spla.spsolve(Kff,-g[free_phase])
        if not np.all(np.isfinite(direction)):info['status']='FAIL_NONFINITE_DIRECTION';break
        row['restricted_linear_residual_inf']=float(np.max(np.abs(Kff@direction[free_phase]+g[free_phase])))
        row['directional_derivative']=float(g@direction)
        if row['directional_derivative']>=0:
            wrong=forced&(((x<=lower+1e-14)&(g<0))|((x>=upper-1e-14)&(g>0)))
            if np.any(wrong):
                candidates=np.flatnonzero(wrong);release=int(candidates[np.argmax(np.abs(g[candidates]))]);forced[release]=False;row['released_forced_index']=release;continue
            info['status']='FAIL_NON_DESCENT_DIRECTION';break
        positive=direction>0;negative=direction<0;alpha=1.
        if np.any(positive):alpha=min(alpha,float(np.min((upper[positive]-x[positive])/direction[positive])))
        if np.any(negative):alpha=min(alpha,float(np.min((lower[negative]-x[negative])/direction[negative])))
        row['blocking_alpha']=alpha
        if alpha<=1e-15:
            # Deterministically activate every geometrically blocking variable;
            # re-solve rather than repeating an identical zero-length step.
            blocking=((direction<0)&(x<=lower+1e-14))|((direction>0)&(x>=upper-1e-14))
            new_blocking=blocking&(~active);row['zero_step_new_blockers']=int(np.sum(new_blocking))
            if not np.any(new_blocking):info['status']='FAIL_ZERO_BLOCKING_STEP';break
            forced|=new_blocking;continue
        new=np.minimum(upper,np.maximum(lower,x+alpha*direction));new[fixed_eq]=lower[fixed_eq]
        row['max_change']=float(np.max(np.abs(new-x)))
        if row['max_change']==0:info['status']='FAIL_ARITHMETIC_STAGNATION';break
        x=new
    else:info['status']='FAIL_ACTIVE_SET_ITERATION_LIMIT'
    q=x-base;g=g0+K@q;info['final_objective']=float(.5*q@(K@q)+g0@q);info['final_gradient_inf']=float(np.max(np.abs(g)));info['final_projection_kkt_inf']=float(np.max(np.abs(phi(x,-g))))
    return x,info
projected=np.minimum(upper,np.maximum(lower,d[pidx]));out['initial_projection_max_abs']=float(np.max(np.abs(projected-d[pidx])));d[pidx]=projected
previous_branch=None
try:
    for sweep in range(1,201):
        if time.monotonic()-start>7100:out['status']='FAIL_TWO_HOUR_LIMIT';break
        before_d=d.copy();before_u=u.copy();r,J,ru,rd,ph=assemble(u,d,lam)
        du=spla.spsolve(J[:nf,:nf],-ru[free])
        if not np.all(np.isfinite(du)):out['status']='FAIL_MECHANICAL_NONFINITE';break
        u.ravel()[free]+=du
        r,J,ru,rd,ph=assemble(u,d,lam);mech=float(np.max(np.abs(ru[free])))
        if mech>1e-12:out['status']='FAIL_MECHANICAL_RESIDUAL';out['mechanical_residual_inf']=mech;break
        K=J[nf:nf+npd,nf:nf+npd].tocsr();base=d[pidx].copy();g0=rd-lam[pidx]
        dp,phase_info=solve_phase_qp(K,base,g0);projection=0.;d[pidx]=dp
        gradient=g0+K@(dp-base);lam[pidx]=-gradient;phase_phi=phi(dp,lam[pidx]);kkt=float(np.max(np.abs(phase_phi)))
        r2,_,ru2,rd2,ph2=assemble(u,d,lam);norm=float(np.max(np.abs(r2)));branch=branches(dp,lam[pidx])
        q,t=gf._update_h_trial(mod,u,hq,ht);assert np.array_equal(lb,lb0) and np.array_equal(hq,hq0) and np.array_equal(ht,ht0)
        minslack=float(np.min(dp-lower));maxupper=float(np.max(dp-upper));rf2=sum(float(ru2[2*ix[n]+1]) for n in nsets['N_UPPER_HOLE'])
        row={'sweep':sweep,'mechanical_solve_residual_inf':mech,'coupled_residual_inf':norm,'mechanical_after_phase_inf':float(np.max(np.abs(r2[:nf]))),'phase_stationarity_inf':float(np.max(np.abs(r2[nf:nf+npd]))),'projection_inf':float(np.max(np.abs(r2[nf+npd:]))),'phase_subproblem_kkt_inf':kkt,'phase_solver':phase_info,'min_damage_minus_lower':minslack,'max_damage_minus_upper':maxupper,'min_damage_change':float(np.min(dp-d0[pidx])),'phase_projection_max_abs':projection,'phase_lower_active':int(np.sum(branch==1)),'phase_upper_active':int(np.sum(branch==2)),'fixed_bound_count':int(np.sum(branch==0)),'branch_changes':0 if previous_branch is None else int(np.sum(branch!=previous_branch)),'max_abs_lambda':float(np.max(np.abs(lam[pidx]))),'min_lambda':float(np.min(lam[pidx])),'max_lambda':float(np.max(lam[pidx])),'relative_damage_change':float(np.max(np.abs(d-before_d))/max(1.,np.max(np.abs(before_d)))),'relative_displacement_change':float(np.max(np.abs(u-before_u))/max(1.,np.max(np.abs(before_u)))),'min_history_increment':float(min(np.min(q-hq),np.min(t-ht))),'rf2_kN':rf2}
        if phase_info['status']=='CONVERGED' and kkt<1e-12:
            hmid={(int(e),g):float(q[i,g-1]) for i,e in enumerate(mod['q_eids']) for g in range(1,5)}
            hmid.update({(int(e),1):float(t[i]) for i,e in enumerate(mod['t_eids'])})
            rfmid={int(n):(0.,0.) for n in nids}
            for n in nsets['N_LOWER_HOLE']:rfmid[n]=(float(ru2[2*ix[n]]),float(ru2[2*ix[n]+1]))
            for n in nsets['N_UPPER_HOLE']:rfmid[n]=(float(ru2[2*ix[n]]),0.)
            rfmid[int(nsets['N_RP'][0])]=(0.,rf2)
            mid=v.sl.audit_full_geometry_case3_increment(nodes,quads,tris,nsets,v.pr.PROPS_MAT,{n:u[ix[n]].tolist() for n in nids},rfmid,{n:float(d[ix[n]]) for n in mod['phase_nids']},{n:float(lam[ix[n]]) for n in mod['phase_nids']},hmid,{n:float(lb[ix[n]]) for n in mod['phase_nids']},{int(nids[i]):float(upper[j]) for j,i in enumerate(pidx)},d_prev_by_nid={n:float(d0[ix[n]]) for n in mod['phase_nids']},pen_c=1.)
            row['intermediate_energy_kNmm']=float(mid['e_total_kNmm'])
        out['sweeps'].append(row);previous_branch=branch;save();print('SWEEP',sweep,'coupled',norm,'KKT',kkt,'phase_iterations',len(phase_info['iterations']),flush=True)
        if minslack < -1e-12 or maxupper > 1e-12:out['status']='FAIL_FEASIBILITY';break
        if phase_info['status']!='CONVERGED' or kkt>=1e-12:out['status']='FAIL_PHASE_'+phase_info['status'];break
        if norm<1e-12:out['status']='CONVERGED';break
    else:out['status']='FAIL_OUTER_SWEEP_LIMIT'
    if out['status']=='CONVERGED':
        r,_,ru,rd,ph=assemble(u,d,lam);rf={int(n):(0.,0.) for n in nids}
        for n in nsets['N_LOWER_HOLE']:rf[n]=(float(ru[2*ix[n]]),float(ru[2*ix[n]+1]))
        for n in nsets['N_UPPER_HOLE']:rf[n]=(float(ru[2*ix[n]]),0.)
        rf2=sum(float(ru[2*ix[n]+1]) for n in nsets['N_UPPER_HOLE']);rf[int(nsets['N_RP'][0])]=(0.,rf2)
        q,t=gf._update_h_trial(mod,u,hq,ht);hnew={}
        for i,e in enumerate(mod['q_eids']):
            for g in range(1,5):hnew[(int(e),g)]=float(q[i,g-1])
        for i,e in enumerate(mod['t_eids']):hnew[(int(e),1)]=float(t[i])
        ud={n:u[ix[n]].tolist() for n in nids};dd={n:float(d[ix[n]]) for n in mod['phase_nids']};ld={n:float(lam[ix[n]]) for n in mod['phase_nids']};lbd={n:float(lb[ix[n]]) for n in mod['phase_nids']};prev={n:float(d0[ix[n]]) for n in mod['phase_nids']};ubd={int(nids[i]):float(upper[j]) for j,i in enumerate(pidx)}
        a=v.sl.audit_full_geometry_case3_increment(nodes,quads,tris,nsets,v.pr.PROPS_MAT,ud,rf,dd,ld,hnew,lbd,ubd,d_prev_by_nid=prev,pen_c=1.)
        work=.5*(prior['increments'][-1]['rf2_recon_kN']+rf2)*(target-donor_u);de=a['e_total_kNmm']-prior['increments'][-1]['e_total_audit_kNmm']
        out.update(seven_residuals=qa.compact_7res(a),audit_pass=bool(a['pass']),rf2_kN=rf2,min_damage_change=float(np.min(d[pidx]-d0[pidx])),min_history_change=float(min(np.min(q-hq),np.min(t-ht))),signed_rp_work_kNmm=float(work),energy_change_kNmm=float(de),energy_defect_kNmm=float(work-de),qualification='Diagnostic state only; same-implementation history law; external work channels unverified.')
        if not a['pass'] or out['min_damage_change'] < -1e-7 or out['min_history_change'] < -1e-7:out['status']='FAIL_FULL_AUDIT'
        else:out['status']='CONVERGED_DIAGNOSTIC_PENDING_REVIEW';np.savez_compressed(ev/'increment16_1427568_kkt_block_candidate.npz',all_nids=np.array(nids),u=u,d=d,lam=lam,hq=q,ht=t)
except TimeoutError as exc:out['status']='FAIL_TWO_HOUR_LIMIT';out['error']=str(exc)
except Exception as exc:out['status']='EXCEPTION';out['error']=repr(exc);raise
finally:out['elapsed_seconds']=time.monotonic()-start;save();print('RESULT',out['status'],flush=True)
