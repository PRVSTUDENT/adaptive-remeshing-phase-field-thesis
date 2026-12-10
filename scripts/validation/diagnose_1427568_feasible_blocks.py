"""One reviewed feasible, fully iterated same-target block diagnostic."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
import csv,hashlib,json,time
from pathlib import Path
import numpy as np
import scipy.sparse.linalg as spla
from scipy.optimize import minimize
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
old_bytes=old.read_bytes();r1_bytes=r1.read_bytes();old_prefix=old_bytes[:old_bytes.upper().find(b'*STEP,')];r1_prefix=r1_bytes[:r1_bytes.upper().find(b'*STEP,')];assert old_prefix==r1_prefix
text=r1_bytes.decode('ascii');lines=text.splitlines();j=next(i for i,s in enumerate(lines) if s.strip().upper()=='*UEL PROPERTY, ELSET=CONSTR_U5')
properties=[float(x.strip()) for x in (lines[j+1]+lines[j+2]).split(',') if x.strip()];assert len(properties)==14 and properties[8]==1.0 and properties[10]==1e-7
assert np.allclose(properties[:5],v.pr.PROPS_MAT,rtol=0,atol=0)
mesh_old=v.sl.parse_case3_mesh_and_sets_from_inp(old);m=v.sl.parse_case3_mesh_and_sets_from_inp(r1)
assert all(mesh_old[k]==m[k] for k in ('nodes','quads','tris','nsets'))
nodes,quads,tris,nsets=m['nodes'],m['quads'],m['tris'],m['nsets'];mod=v.pr.build_sparse_model(nodes,quads,tris,nsets,v.pr.PROPS_MAT);nids,ix,pidx=mod['all_nids'],mod['nid_to_idx'],mod['phase_idx']
z=np.load(donor);assert np.array_equal(nids,z['all_nids']) and np.array_equal(mod['q_eids'],z['q_eids']) and np.array_equal(mod['t_eids'],z['t_eids'])
u=z['u'].copy();d=z['d'].copy();lam=z['lam'].copy();lb=z['lb'].copy();hq=z['hq'].copy();ht=z['ht'].copy();d0=d.copy()
assert hq.shape==(len(mod['q_eids']),4) and ht.shape==(len(mod['t_eids']),)
upper_by_nid={};raw=Path(os.environ['TEMP'])/'1427568_raw'/'uel_rollback_snapshots.csv'
assert sha(raw)=='A1DA4E9F21691854C53BF9DA9A3E8102061E67F929FA61612323DCCDAD4717D2'
with raw.open(newline='') as f:
    for row in csv.DictReader(f):
        if row['Event'].strip()=='LOP2_COMMIT' and int(row['Step'])==3 and int(row['Increment'])==15 and row['Kind'].strip()=='NODE':upper_by_nid[int(row['Idx2'])]=float(row['Val4'])
assert len(upper_by_nid)==len(pidx) and set(upper_by_nid)==set(int(n) for n in mod['phase_nids'])
upper=np.array([upper_by_nid[int(nids[i])] for i in pidx]);lower=lb[pidx].copy();assert np.all(lower<=upper)
assert np.all(upper==1.)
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
path=ev/'increment16_1427568_feasible_blocks.json'
out={'status':'RUNNING','pbs_submissions':0,'model_authentication':{'r1_sha256':sha(r1),'uel_sha256':sha(uel),'donor_sha256':expected,'identical_prestep_prefix_sha256':hashlib.sha256(r1_prefix).hexdigest().upper(),'identical_nodes_connectivity_sets':True,'physical_properties':properties[:5],'unit_projection_penalty':properties[8],'production_commit_stationarity_tolerance':properties[9],'production_commit_feasibility_tolerance':properties[10],'upper_bound_count':len(upper),'upper_bound_min':float(upper.min()),'upper_bound_max':float(upper.max())},'donor_u2_mm':donor_u,'target_u2_mm':target,'sweeps':[],'phase_method':'L-BFGS-B on exact centered quadratic, projected KKT tolerance 1e-12; no trial-history accumulation','max_sweeps':200}
def save():path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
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
        bounds=list(zip((lower-base).tolist(),(upper-base).tolist()))
        def fg(q):
            if time.monotonic()-start>7100:raise TimeoutError('two-hour diagnostic ceiling')
            kq=K@q;return .5*float(q@kq)+float(g0@q),kq+g0
        result=minimize(fg,np.zeros(npd),jac=True,method='L-BFGS-B',bounds=bounds,options={'maxiter':5000,'maxfun':10000,'maxls':40,'ftol':1e-15,'gtol':1e-12})
        raw_phase=base+result.x;dp=np.minimum(upper,np.maximum(lower,raw_phase));projection=float(np.max(np.abs(dp-raw_phase)));d[pidx]=dp
        gradient=g0+K@(dp-base);lam[pidx]=-gradient;phase_phi=phi(dp,lam[pidx]);kkt=float(np.max(np.abs(phase_phi)))
        r2,_,ru2,rd2,ph2=assemble(u,d,lam);norm=float(np.max(np.abs(r2)));branch=branches(dp,lam[pidx])
        q,t=gf._update_h_trial(mod,u,hq,ht);assert np.array_equal(lb,lb0) and np.array_equal(hq,hq0) and np.array_equal(ht,ht0)
        minslack=float(np.min(dp-lower));maxupper=float(np.max(dp-upper));rf2=sum(float(ru2[2*ix[n]+1]) for n in nsets['N_UPPER_HOLE'])
        row={'sweep':sweep,'mechanical_solve_residual_inf':mech,'coupled_residual_inf':norm,'mechanical_after_phase_inf':float(np.max(np.abs(r2[:nf]))),'phase_stationarity_inf':float(np.max(np.abs(r2[nf:nf+npd]))),'projection_inf':float(np.max(np.abs(r2[nf+npd:]))),'phase_subproblem_kkt_inf':kkt,'phase_solver_success':bool(result.success),'phase_solver_message':str(result.message),'phase_solver_iterations':int(result.nit),'phase_solver_evaluations':int(result.nfev),'min_damage_minus_lower':minslack,'max_damage_minus_upper':maxupper,'min_damage_change':float(np.min(dp-d0[pidx])),'phase_projection_max_abs':projection,'phase_lower_active':int(np.sum(branch==1)),'phase_upper_active':int(np.sum(branch==2)),'fixed_bound_count':int(np.sum(branch==0)),'branch_changes':0 if previous_branch is None else int(np.sum(branch!=previous_branch)),'max_abs_lambda':float(np.max(np.abs(lam[pidx]))),'min_lambda':float(np.min(lam[pidx])),'max_lambda':float(np.max(lam[pidx])),'relative_damage_change':float(np.max(np.abs(d-before_d))/max(1.,np.max(np.abs(before_d)))),'relative_displacement_change':float(np.max(np.abs(u-before_u))/max(1.,np.max(np.abs(before_u)))),'min_history_increment':float(min(np.min(q-hq),np.min(t-ht))),'rf2_kN':rf2}
        out['sweeps'].append(row);previous_branch=branch;save();print('SWEEP',sweep,'coupled',norm,'KKT',kkt,'phase_iterations',result.nit,flush=True)
        if minslack < -1e-12 or maxupper > 1e-12:out['status']='FAIL_FEASIBILITY';break
        if kkt>1e-12:out['status']='FAIL_PHASE_SUBPROBLEM_KKT';break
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
        else:out['status']='CONVERGED_DIAGNOSTIC_PENDING_REVIEW';np.savez_compressed(ev/'increment16_1427568_feasible_block_candidate.npz',all_nids=np.array(nids),u=u,d=d,lam=lam,hq=q,ht=t)
except TimeoutError as exc:out['status']='FAIL_TWO_HOUR_LIMIT';out['error']=str(exc)
except Exception as exc:out['status']='EXCEPTION';out['error']=repr(exc);raise
finally:out['elapsed_seconds']=time.monotonic()-start;save();print('RESULT',out['status'],flush=True)
