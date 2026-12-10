"""Reviewed one-target, zero-PBS replay of failed 1427568 increment 16."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
import csv, hashlib, json, time
from pathlib import Path
import numpy as np
import scipy.sparse.linalg as spla
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa
from scripts.validation import analyze_1427313_r3_solve as front

ev=Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve')
a=json.loads((ev/'production_1427568_prebound_scientific_audit.json').read_text())
assert a['all_increments_seven_residual_pass'] and a['all_rollbacks_pass'] and not a['chronological_quarantine']['triggered']
assert a['fil_records_without_uel_commit_excluded']==[[3,16]] and len(a['increments'])==27
assert max(r['post_lb_recurrence_max_abs_error'] for r in a['increments'])<=1e-12
dp=ev/'dc_ext_r1_step3_terminal_state_prebound.npz'; expected=a['exported_donors']['terminal_state'][1]
assert hashlib.sha256(dp.read_bytes()).hexdigest().upper()==expected
z=np.load(dp); assert int(z['step'])==3 and int(z['inc'])==15
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH); nodes,quads,tris,nsets=m['nodes'],m['quads'],m['tris'],m['nsets']
mod=v.pr.build_sparse_model(nodes,quads,tris,nsets,v.pr.PROPS_MAT); nids,ix,pidx=mod['all_nids'],mod['nid_to_idx'],mod['phase_idx']
assert np.array_equal(nids,z['all_nids']) and np.array_equal(mod['q_eids'],z['q_eids']) and np.array_equal(mod['t_eids'],z['t_eids'])
u=z['u'].copy(); d=z['d'].copy(); lam=z['lam'].copy(); lb=z['lb'].copy(); hq=z['hq'].copy(); ht=z['ht'].copy()
assert all(np.all(np.isfinite(x)) for x in (u,d,lam,lb,hq,ht))
assert hq.shape==(len(mod['q_eids']),4) and ht.shape==(len(mod['t_eids']),)
donor_u=float(z['u2_total_mm']); target=donor_u+0.005*1e-8
fixed=set()
for s in ('N_LOWER_HOLE','N_UPPER_HOLE','N_RP'):
    for n in nsets[s]: fixed.update((2*ix[n],2*ix[n]+1))
free=np.array([k for k in range(2*len(nids)) if k not in fixed],dtype=np.int64); nf=len(free); npd=len(pidx)
for n in nsets['N_UPPER_HOLE']: u[ix[n],1]=target
u[ix[int(nsets['N_RP'][0])],1]=target
lb0=lb.copy(); hq0=hq.copy(); ht0=ht.copy(); initial_d=d.copy()
def active(dd,ll):
    dp=dd[pidx]; lp=ll[pidx]; low=lb[pidx]; fixed=np.abs(1-low)<=1e-14; zv=dp+lp
    return np.where(fixed,0,np.where(zv<low,1,np.where(zv>1,2,3)))
def assemble(uu,dd,ll,jac): return gf._assemble_monolithic(mod,uu,dd,ll,lb,hq,ht,free,pidx,include_kdu=jac)
def tip(arr):
    means={e:sum(float(arr[ix[n]]) for n in c)/len(c) for x in (quads,tris) for e,c in x.items()}
    return front.connected_elem_front_set(nodes,quads,tris,means)['tip_x_mm']
watch=[1006171,1006179,1005449,1001795]; history={str(n):[] for n in watch}
raw=Path(os.environ['TEMP'])/'1427568_raw'/'uel_rollback_snapshots.csv'
with raw.open(newline='') as f:
    for row in csv.DictReader(f):
        if row['Event'].strip()!='LOP2_COMMIT' or row['Kind'].strip()!='NODE': continue
        nid=int(row['Idx2'])
        if nid in watch:
            history[str(nid)].append({'step':int(row['Step']),'inc':int(row['Increment']),'damage':float(row['Val2']),'post_bound':float(row['Val3']),'multiplier':float(row['Val6'])})
assert all(len(history[str(n)])==27 for n in watch)
initial=np.load(v.EQ_NPZ_PATH); phase_indices={int(n):i for i,n in enumerate(initial['phase_nids'])}
for n in watch:
    pre=float(initial['lb_mapped_conservative'][phase_indices[n]]); previous_branch=None
    for row in history[str(n)]:
        value=row['damage']+row['multiplier']
        branch='fixed' if abs(1.-pre)<=1e-14 else ('lower' if value<pre else ('upper' if value>1. else 'free'))
        row.update(pre_bound=pre,offline_branch=branch,branch_changed=previous_branch is not None and branch!=previous_branch)
        previous_branch=branch; pre=row['post_bound']
out={'donor_sha256':expected,'donor_u2_mm':donor_u,'target_u2_mm':target,'target_derivation':'Step-3 terminal committed U2 plus (0.005 mm amplitude span * 1e-8 failed time increment); no failed FIL used','pbs_submissions':0,'status':'RUNNING','node_history':history,'iterations':[],'rollback_checks':0}
path=ev/'increment16_1427568_offline_replay.json'
def save(): path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
previous_active=None; start=time.monotonic()
try:
    for corrections in range(101):
        r,J,ru,rd,phi=assemble(u,d,lam,True); norm=float(np.max(np.abs(r))); av=active(d,lam)
        row={'evaluation':corrections+1,'accepted_corrections':corrections,'residual_inf':norm,'mechanical_residual_inf':float(np.max(np.abs(r[:nf]))),'phase_residual_inf':float(np.max(np.abs(r[nf:nf+npd]))),'complementarity_residual_inf':float(np.max(np.abs(r[nf+npd:]))),'active_fixed':int(np.sum(av==0)),'active_lower':int(np.sum(av==1)),'active_upper':int(np.sum(av==2)),'active_free':int(np.sum(av==3)),'active_changes_since_previous':0 if previous_active is None else int(np.sum(av!=previous_active)),'nodes':{},'trials':[]}
        previous_active=av
        for n in watch:
            j=ix[n]; pi=np.flatnonzero(pidx==j); assert len(pi)==1
            row['nodes'][str(n)]={'damage':float(d[j]),'bound':float(lb[j]),'multiplier':float(lam[j]),'offline_branch':int(av[pi[0]])}
        out['iterations'].append(row); save(); print('EVAL',corrections+1,'RESIDUAL',norm,flush=True)
        if norm<1e-12: out['status']='CONVERGED'; break
        if corrections==100: out['status']='FAIL_CORRECTION_LIMIT'; break
        delta=spla.spsolve(J,-r)
        if not np.all(np.isfinite(delta)): out['status']='FAIL_NONFINITE_NEWTON_STEP'; break
        accepted=False
        for halves in range(9):
            alpha=2.0**(-halves); ut=u.copy(); dt=d.copy(); lt=lam.copy()
            ut.ravel()[free]+=alpha*delta[:nf]; dt[pidx]+=alpha*delta[nf:nf+npd]; lt[pidx]+=alpha*delta[nf+npd:]
            rt,_,_,_,_=assemble(ut,dt,lt,False); trial=float(np.max(np.abs(rt)))
            assert np.array_equal(lb,lb0) and np.array_equal(hq,hq0) and np.array_equal(ht,ht0); out['rollback_checks']+=1
            row['trials'].append({'alpha':alpha,'residual_inf':trial if np.isfinite(trial) else None})
            if np.isfinite(trial) and (trial<norm or trial<1e-12): u,d,lam=ut,dt,lt; row['accepted_alpha']=alpha; accepted=True; break
        save()
        if not accepted: out['status']='FAIL_LINE_SEARCH_NO_DECREASE'; break
    if out['status']=='CONVERGED':
        r,_,ru,rd,phi=assemble(u,d,lam,False); rf={int(n):(0.,0.) for n in nids}
        for n in nsets['N_LOWER_HOLE']: rf[n]=(float(ru[2*ix[n]]),float(ru[2*ix[n]+1]))
        for n in nsets['N_UPPER_HOLE']: rf[n]=(float(ru[2*ix[n]]),0.)
        rf2=sum(float(ru[2*ix[n]+1]) for n in nsets['N_UPPER_HOLE']); rf[int(nsets['N_RP'][0])]=(0.,rf2)
        q,t=gf._update_h_trial(mod,u,hq,ht); hnew={}
        for i,e in enumerate(mod['q_eids']):
            for g in range(1,5): hnew[(int(e),g)]=float(q[i,g-1])
        for i,e in enumerate(mod['t_eids']): hnew[(int(e),1)]=float(t[i])
        ud={n:u[ix[n]].tolist() for n in nids}; dd={n:float(d[ix[n]]) for n in mod['phase_nids']}; ld={n:float(lam[ix[n]]) for n in mod['phase_nids']}; lbmap={n:float(lb[ix[n]]) for n in mod['phase_nids']}; prev={n:float(initial_d[ix[n]]) for n in mod['phase_nids']}; upper={n:1. for n in mod['phase_nids']}
        audit=v.sl.audit_full_geometry_case3_increment(nodes,quads,tris,nsets,v.pr.PROPS_MAT,ud,rf,dd,ld,hnew,lbmap,upper,d_prev_by_nid=prev,pen_c=1.)
        work=.5*(a['increments'][-1]['rf2_recon_kN']+rf2)*(target-donor_u); de=audit['e_total_kNmm']-a['increments'][-1]['e_total_audit_kNmm']
        out.update(seven_residuals=qa.compact_7res(audit),audit_pass=bool(audit['pass']),rf2_kN=rf2,min_damage_change=float(np.min(d[pidx]-initial_d[pidx])),max_damage_change=float(np.max(d[pidx]-initial_d[pidx])),min_history_change=float(min(np.min(q-hq),np.min(t-ht))),front_before_mm=tip(initial_d),front_after_mm=tip(d),signed_rp_work_kNmm=float(work),energy_change_kNmm=float(de),energy_defect_kNmm=float(work-de),qualification='Diagnostic state only; same-implementation GP history check; work channels not independently verified.')
        if not audit['pass'] or out['min_damage_change'] < -1e-7 or out['min_history_change'] < -1e-7: out['status']='FAIL_AUDIT'
        else:
            out['status']='CONVERGED_DIAGNOSTIC_PENDING_REVIEW'
            np.savez_compressed(ev/'increment16_1427568_offline_candidate.npz',all_nids=np.array(nids),u=u,d=d,lam=lam,hq=q,ht=t)
except Exception as exc:
    out['status']='EXCEPTION'; out['error']=repr(exc); raise
finally:
    out['elapsed_seconds']=time.monotonic()-start; save(); print('RESULT',out['status'],flush=True)
