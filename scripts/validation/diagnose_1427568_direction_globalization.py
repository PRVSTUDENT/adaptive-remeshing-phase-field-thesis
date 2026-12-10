"""One reviewed same-target semismooth direction/globalization diagnostic."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
import hashlib,json,time
from pathlib import Path
import numpy as np
import scipy.sparse.linalg as spla
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa

ev=Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve')
audit0=json.loads((ev/'production_1427568_prebound_scientific_audit.json').read_text()); old=json.loads((ev/'increment16_1427568_offline_replay.json').read_text())
assert audit0['all_increments_seven_residual_pass'] and audit0['all_rollbacks_pass'] and old['status']=='FAIL_LINE_SEARCH_NO_DECREASE'
donor=ev/'dc_ext_r1_step3_terminal_state_prebound.npz'; expected=audit0['exported_donors']['terminal_state'][1]
assert hashlib.sha256(donor.read_bytes()).hexdigest().upper()==expected
z=np.load(donor); m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH); nodes,quads,tris,nsets=m['nodes'],m['quads'],m['tris'],m['nsets']
mod=v.pr.build_sparse_model(nodes,quads,tris,nsets,v.pr.PROPS_MAT); nids,ix,pidx=mod['all_nids'],mod['nid_to_idx'],mod['phase_idx']
assert np.array_equal(nids,z['all_nids']) and np.array_equal(mod['q_eids'],z['q_eids']) and np.array_equal(mod['t_eids'],z['t_eids'])
u=z['u'].copy(); d=z['d'].copy(); lam=z['lam'].copy(); lb=z['lb'].copy(); hq=z['hq'].copy(); ht=z['ht'].copy(); initial_d=d.copy()
lb0=lb.copy(); hq0=hq.copy(); ht0=ht.copy(); donor_u=float(z['u2_total_mm']); target=old['target_u2_mm']; assert abs(target-(donor_u+0.005e-8))<1e-16
fixed=set()
for s in ('N_LOWER_HOLE','N_UPPER_HOLE','N_RP'):
    for n in nsets[s]: fixed.update((2*ix[n],2*ix[n]+1))
free=np.array([k for k in range(2*len(nids)) if k not in fixed],dtype=np.int64); nf=len(free); npd=len(pidx)
def assemble(uu,dd,ll,jac): return gf._assemble_monolithic(mod,uu,dd,ll,lb,hq,ht,free,pidx,include_kdu=jac)
def move(delta,alpha):
    ut=u.copy(); dt=d.copy(); lt=lam.copy(); ut.ravel()[free]+=alpha*delta[:nf]; dt[pidx]+=alpha*delta[nf:nf+npd]; lt[pidx]+=alpha*delta[nf+npd:]; return ut,dt,lt
def branch(dd,ll):
    dp=dd[pidx]; low=lb[pidx]; z=dp+ll[pidx]; fixed=np.abs(1-low)<=1e-14
    return np.where(fixed,0,np.where(z<low,1,np.where(z>1,2,3)))
def hist_active(uu):
    q,t=gf._update_h_trial(mod,uu,hq,ht); return q>hq+1e-14,t>ht+1e-14
def blocks(r): return {'mechanical':float(np.max(np.abs(r[:nf]))),'phase':float(np.max(np.abs(r[nf:nf+npd]))),'complementarity':float(np.max(np.abs(r[nf+npd:])))}
path=ev/'increment16_1427568_direction_globalization.json'
out={'donor_sha256':expected,'donor_u2_mm':donor_u,'target_u2_mm':target,'pbs_submissions':0,'status':'RUNNING','iterations':[],'rejected_trial_immutable_checks':0,'strategy':'same equations; strict infinity-norm decrease, extend alpha through 2^-30; if no descent, one damped least-squares direction via LSMR damp=1e-4'}
def save(): path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
start=time.monotonic()
try:
    r0,_,_,_,_=assemble(u,d,lam,False); out['unchanged_displacement_residual_inf']=float(np.max(np.abs(r0))); out['unchanged_displacement_blocks']=blocks(r0)
    for n in nsets['N_UPPER_HOLE']: u[ix[n],1]=target
    u[ix[int(nsets['N_RP'][0])],1]=target
    alt_used=False; prev_branch=None
    for k in range(201):
        if time.monotonic()-start>7100: out['status']='FAIL_TWO_HOUR_LIMIT'; break
        r,J,ru,rd,phi=assemble(u,d,lam,True); norm=float(np.max(np.abs(r))); br=branch(d,lam)
        row={'evaluation':k+1,'accepted_corrections':k,'residual_inf':norm,'block_norms':blocks(r),'active_counts':{str(i):int(np.sum(br==i)) for i in range(4)},'branch_changes_since_previous':0 if prev_branch is None else int(np.sum(br!=prev_branch)),'min_damage_minus_bound':float(np.min(d[pidx]-lb[pidx])),'min_damage_change':float(np.min(d[pidx]-initial_d[pidx])),'max_damage':float(np.max(d[pidx])),'trials':[]}; out['iterations'].append(row); prev_branch=br
        if k<2:
            oldnorm=old['iterations'][k]['residual_inf']; row['prior_replay_residual']=oldnorm
            if abs(norm-oldnorm)>1e-12+1e-9*abs(oldnorm): out['status']='FAIL_REPRODUCTION'; break
        save(); print('EVAL',k+1,'RESIDUAL',norm,flush=True)
        if norm<1e-12: out['status']='CONVERGED'; break
        if k==200: out['status']='FAIL_CORRECTION_LIMIT'; break
        delta=spla.spsolve(J,-r)
        if not np.all(np.isfinite(delta)): out['status']='FAIL_NONFINITE_NEWTON_STEP'; break
        jd=J@delta; numerator=float(np.max(np.abs(jd+r))); matrix_norm=float(np.max(np.asarray(abs(J).sum(axis=1)).ravel())); denominator=matrix_norm*float(np.max(np.abs(delta)))+norm
        row['linear_backward_error']=numerator/denominator if denominator else 0.; row['linear_residual_inf']=numerator
        if k==1:
            margins=np.minimum(np.abs(d[pidx]+lam[pidx]-lb[pidx]),np.abs(d[pidx]+lam[pidx]-1.))
            row['switching_margin_quantiles']=np.quantile(margins,[0,.01,.1,.5,1.]).tolist(); row['switching_margin_below_1e-10']=int(np.sum(margins<1e-10))
            hbase=hist_active(u); row['directional_consistency']=[]
            for eps in (1e-4,1e-6,1e-8):
                ut,dt,lt=move(delta,eps); rt,_,_,_,_=assemble(ut,dt,lt,False); diff=(rt-r)/eps; den=max(float(np.max(np.abs(jd))),1e-300)
                row['directional_consistency'].append({'epsilon':eps,'relative_inf_error':float(np.max(np.abs(diff-jd)))/den,'branch_changes':int(np.sum(branch(dt,lt)!=br))})
        accepted=False
        for halves in range(31):
            alpha=2.**(-halves); ut,dt,lt=move(delta,alpha); rt,_,_,_,_=assemble(ut,dt,lt,False); trial=float(np.max(np.abs(rt)))
            assert np.array_equal(lb,lb0) and np.array_equal(hq,hq0) and np.array_equal(ht,ht0); out['rejected_trial_immutable_checks']+=1
            tr={'halvings':halves,'alpha':alpha,'residual_inf':trial if np.isfinite(trial) else None,'block_norms':blocks(rt),'branch_changes':int(np.sum(branch(dt,lt)!=br))}
            if k==1:
                htst=hist_active(ut);tr['history_active_switches']=int(np.sum(htst[0]!=hbase[0])+np.sum(htst[1]!=hbase[1]))
            row['trials'].append(tr)
            if np.isfinite(trial) and (trial<norm or trial<1e-12):
                if k==0 and (alpha!=old['iterations'][0]['accepted_alpha'] or abs(trial-old['iterations'][0]['trials'][-1]['residual_inf'])>1e-12): out['status']='FAIL_REPRODUCTION'; break
                u,d,lam=ut,dt,lt;row['accepted_alpha']=alpha;accepted=True;break
        if out['status']=='FAIL_REPRODUCTION':break
        if not accepted and not alt_used:
            alt_used=True; ls=spla.lsmr(J,-r,damp=1e-4,atol=1e-10,btol=1e-10,maxiter=100); alt=ls[0]
            row['alternative']={'method':'LSMR damped least squares, damp=1e-4, maxiter=100','istop':int(ls[1]),'iterations':int(ls[2]),'trials':[]}
            for halves in range(31):
                alpha=2.**(-halves);ut,dt,lt=move(alt,alpha);rt,_,_,_,_=assemble(ut,dt,lt,False);trial=float(np.max(np.abs(rt)))
                assert np.array_equal(lb,lb0) and np.array_equal(hq,hq0) and np.array_equal(ht,ht0);out['rejected_trial_immutable_checks']+=1
                row['alternative']['trials'].append({'alpha':alpha,'residual_inf':trial if np.isfinite(trial) else None,'branch_changes':int(np.sum(branch(dt,lt)!=br))})
                if np.isfinite(trial) and (trial<norm or trial<1e-12): u,d,lam=ut,dt,lt;row['alternative']['accepted_alpha']=alpha;accepted=True;break
        save()
        if not accepted:out['status']='FAIL_NO_DESCENT';break
    if out['status']=='CONVERGED':
        r,_,ru,rd,phi=assemble(u,d,lam,False);rf={int(n):(0.,0.) for n in nids}
        for n in nsets['N_LOWER_HOLE']:rf[n]=(float(ru[2*ix[n]]),float(ru[2*ix[n]+1]))
        for n in nsets['N_UPPER_HOLE']:rf[n]=(float(ru[2*ix[n]]),0.)
        rf2=sum(float(ru[2*ix[n]+1]) for n in nsets['N_UPPER_HOLE']);rf[int(nsets['N_RP'][0])]=(0.,rf2)
        q,t=gf._update_h_trial(mod,u,hq,ht);hnew={}
        for i,e in enumerate(mod['q_eids']):
            for g in range(1,5):hnew[(int(e),g)]=float(q[i,g-1])
        for i,e in enumerate(mod['t_eids']):hnew[(int(e),1)]=float(t[i])
        ud={n:u[ix[n]].tolist() for n in nids};dd={n:float(d[ix[n]]) for n in mod['phase_nids']};ld={n:float(lam[ix[n]]) for n in mod['phase_nids']};lbmap={n:float(lb[ix[n]]) for n in mod['phase_nids']};prev={n:float(initial_d[ix[n]]) for n in mod['phase_nids']};upper={n:1. for n in mod['phase_nids']}
        a=v.sl.audit_full_geometry_case3_increment(nodes,quads,tris,nsets,v.pr.PROPS_MAT,ud,rf,dd,ld,hnew,lbmap,upper,d_prev_by_nid=prev,pen_c=1.)
        work=.5*(audit0['increments'][-1]['rf2_recon_kN']+rf2)*(target-donor_u);de=a['e_total_kNmm']-audit0['increments'][-1]['e_total_audit_kNmm']
        out.update(seven_residuals=qa.compact_7res(a),audit_pass=bool(a['pass']),rf2_kN=rf2,min_damage_change=float(np.min(d[pidx]-initial_d[pidx])),max_damage_change=float(np.max(d[pidx]-initial_d[pidx])),min_history_change=float(min(np.min(q-hq),np.min(t-ht))),signed_rp_work_kNmm=float(work),energy_change_kNmm=float(de),energy_defect_kNmm=float(work-de),qualification='Diagnostic state only; same-implementation GP history check; work channels unverified.')
        if not a['pass'] or out['min_damage_change'] < -1e-7 or out['min_history_change'] < -1e-7:out['status']='FAIL_AUDIT'
        else:
            out['status']='CONVERGED_DIAGNOSTIC_PENDING_REVIEW';np.savez_compressed(ev/'increment16_1427568_globalization_candidate.npz',all_nids=np.array(nids),u=u,d=d,lam=lam,hq=q,ht=t)
except Exception as exc:
    out['status']='EXCEPTION';out['error']=repr(exc);raise
finally:
    out['elapsed_seconds']=time.monotonic()-start;save();print('RESULT',out['status'],flush=True)
