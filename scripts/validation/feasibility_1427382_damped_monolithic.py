"""One reviewer-authorized offline damped monolithic solve, zero PBS."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
import json
import time
from pathlib import Path
import numpy as np
import scipy.sparse.linalg as spla
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa

ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
text=(ev/'hold_committed_snapshot_raw.txt').read_text(encoding='utf-8-sig')
snap=json.loads(text.split('JSON_BEGIN',1)[1].split('JSON_END',1)[0])
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH); nodes,quads,tris,nsets=m['nodes'],m['quads'],m['tris'],m['nsets']
mod=v.pr.build_sparse_model(nodes,quads,tris,nsets,v.pr.PROPS_MAT); nids=mod['all_nids']; ix=mod['nid_to_idx']; pidx=mod['phase_idx']
ze=np.load(v.EQ_NPZ_PATH); assert np.array_equal(np.array(nids),ze['all_nids'])
u=ze['u_eq'].copy(); d=np.zeros(len(nids)); lb=np.zeros(len(nids)); lam=np.zeros(len(nids))
for n,x in snap['nodes'].items():
    j=ix[int(n)]; d[j]=lb[j]=float(x[1]); lam[j]=float(x[5])
assert max(abs(d[ix[int(n)]]-float(x)) for n,x in zip(ze['phase_nids'],ze['d_eq']))<1e-12
h={(int(x[0]),int(x[1])):float(x[3]) for x in snap['gps']}; assert len(h)==42410
hq=np.array([[h[(int(e),g)] for g in range(1,5)] for e in mod['q_eids']]); ht=np.array([h[(int(e),1)] for e in mod['t_eids']])
target=0.045636140991636376
fixed=set()
for s in ('N_LOWER_HOLE','N_UPPER_HOLE','N_RP'):
    for n in nsets[s]: fixed.update((2*ix[n],2*ix[n]+1))
for n in nsets['N_UPPER_HOLE']: u[ix[n],1]=target
u[ix[int(nsets['N_RP'][0])],1]=target
free=np.array([k for k in range(2*len(nids)) if k not in fixed],dtype=np.int64); nf=len(free); npd=len(pidx)
out={'strategy':'monolithic semismooth Newton with infinity-norm residual backtracking: alpha=1,1/2,...,1/256; accept first finite strict residual decrease or residual below 1e-12; 40 Newton iterations maximum; stop on failed line search','starting_state':'1427382 Step-1 Hold inc 1 lossless committed nodes/GPs and authenticated offline-equivalent displacement','target_u2_mm':target,'pbs_submissions':0,'status':'RUNNING','iterations':[]}
path=ev/'damped_monolithic_1427382_feasibility.json'
def save(): path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
def assemble(uu,dd,ll,jac): return gf._assemble_monolithic(mod,uu,dd,ll,lb,hq,ht,free,pidx,include_kdu=jac)
save(); start=time.monotonic()
try:
    for it in range(1,41):
        r,J,ru,rd,phi=assemble(u,d,lam,True); norm=float(np.max(np.abs(r)))
        row={'iteration':it,'residual_inf':norm,'trials':[]}; out['iterations'].append(row); save()
        print('ITER',it,'residual',norm,flush=True)
        if norm<1e-12:
            out['status']='CONVERGED_PENDING_FULL_AUDIT'; break
        delta=spla.spsolve(J,-r)
        if not np.all(np.isfinite(delta)): out['status']='FAIL_NONFINITE_NEWTON_STEP'; break
        accepted=False
        for halves in range(9):
            alpha=2.0**(-halves); ut=u.copy(); dt=d.copy(); lt=lam.copy()
            ut.ravel()[free]+=alpha*delta[:nf]; dt[pidx]+=alpha*delta[nf:nf+npd]; lt[pidx]+=alpha*delta[nf+npd:]
            rt,_,_,_,_=assemble(ut,dt,lt,False); trial=float(np.max(np.abs(rt)))
            row['trials'].append({'halvings':halves,'alpha':alpha,'residual_inf':trial if np.isfinite(trial) else None})
            if np.isfinite(trial) and (trial<norm or trial<1e-12):
                u,d,lam=ut,dt,lt; row['accepted_alpha']=alpha; accepted=True; break
        save()
        if not accepted: out['status']='FAIL_LINE_SEARCH_NO_DECREASE'; break
    else: out['status']='FAIL_NEWTON_ITERATION_LIMIT'
    out['elapsed_seconds']=time.monotonic()-start
    if out['status']=='CONVERGED_PENDING_FULL_AUDIT':
        r,_,ru,rd,phi=assemble(u,d,lam,False)
        rf={int(n):(0.0,0.0) for n in nids}
        for n in nsets['N_LOWER_HOLE']: rf[n]=(float(ru[2*ix[n]]),float(ru[2*ix[n]+1]))
        for n in nsets['N_UPPER_HOLE']: rf[n]=(float(ru[2*ix[n]]),0.0)
        rf2=sum(float(ru[2*ix[n]+1]) for n in nsets['N_UPPER_HOLE']); rf[int(nsets['N_RP'][0])]=(0.0,rf2)
        hq_new,ht_new=gf._update_h_trial(mod,u,hq,ht); hnew={}
        for i,e in enumerate(mod['q_eids']):
            for g in range(1,5): hnew[(int(e),g)]=float(hq_new[i,g-1])
        for i,e in enumerate(mod['t_eids']): hnew[(int(e),1)]=float(ht_new[i])
        ud={n:u[ix[n]].tolist() for n in nids}; dd={n:float(d[ix[n]]) for n in mod['phase_nids']}; ld={n:float(lam[ix[n]]) for n in mod['phase_nids']}; lbmap={n:float(lb[ix[n]]) for n in mod['phase_nids']}; upper={n:1.0 for n in mod['phase_nids']}
        audit=v.sl.audit_full_geometry_case3_increment(nodes,quads,tris,nsets,v.pr.PROPS_MAT,ud,rf,dd,ld,hnew,lbmap,upper,d_prev_by_nid=lbmap,pen_c=1.0)
        out['seven_residuals']=qa.compact_7res(audit); out['rf2_kN']=rf2
        out['max_damage_growth']=float(np.max(d[pidx]-lb[pidx])); out['min_damage_growth']=float(np.min(d[pidx]-lb[pidx])); out['history_min_growth']=min(hnew[k]-h[k] for k in h)
        out['signed_work_since_hold_kNmm']=0.5*(3.0367920504152033+rf2)*(target-0.045136140991636375)
        out['energy_change_kNmm']=audit['e_total_kNmm']-0.08230858190058982
        out['energy_defect_kNmm']=out['signed_work_since_hold_kNmm']-out['energy_change_kNmm']
        out['qualification']='Energy and potential discontinuous jump require independent review; this numerical equilibrium alone is not proof of stability.'
        out['status']='CONVERGED_FULL_AUDIT_PASS_PENDING_SCIENTIFIC_REVIEW' if audit['pass'] and out['min_damage_growth']>=-1e-7 and out['history_min_growth']>=-1e-7 else 'FAIL_FULL_AUDIT'
        np.savez_compressed(ev/'damped_monolithic_1427382_candidate.npz',all_nids=np.array(nids),u=u,d=d,lam=lam,gp_eids=np.array([k[0] for k in hnew]),gp_kpts=np.array([k[1] for k in hnew]),h=np.array(list(hnew.values())))
except Exception as exc:
    out['status']='EXCEPTION'; out['error']=repr(exc); out['elapsed_seconds']=time.monotonic()-start; save(); raise
save(); print('RESULT',out['status'],flush=True)
