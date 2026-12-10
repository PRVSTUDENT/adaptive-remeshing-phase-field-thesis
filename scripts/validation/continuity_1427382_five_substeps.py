"""Bounded user-directed offline continuity test; no PBS, no restart."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'; os.environ['OMP_NUM_THREADS']='1'
import json, time
from pathlib import Path
import numpy as np
import scipy.sparse.linalg as spla
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import resolve_qa07_to_qa10_and_donor_212 as qa
from scripts.validation import analyze_1427313_r3_solve as front

ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
raw=(ev/'hold_committed_snapshot_raw.txt').read_text(encoding='utf-8-sig')
snap=json.loads(raw.split('JSON_BEGIN',1)[1].split('JSON_END',1)[0])
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
nodes,quads,tris,nsets=m['nodes'],m['quads'],m['tris'],m['nsets']
mod=v.pr.build_sparse_model(nodes,quads,tris,nsets,v.pr.PROPS_MAT)
nids,ix,pidx=mod['all_nids'],mod['nid_to_idx'],mod['phase_idx']
ze=np.load(v.EQ_NPZ_PATH); assert np.array_equal(nids,ze['all_nids'])
u=ze['u_eq'].copy(); d=np.zeros(len(nids)); lam=np.zeros(len(nids))
for n,x in snap['nodes'].items():
    j=ix[int(n)]; d[j]=float(x[1]); lam[j]=float(x[5])
assert max(abs(d[ix[int(n)]]-float(x)) for n,x in zip(ze['phase_nids'],ze['d_eq']))<1e-12
h={(int(x[0]),int(x[1])):float(x[3]) for x in snap['gps']}; assert len(h)==42410
hq=np.array([[h[(int(e),g)] for g in range(1,5)] for e in mod['q_eids']]); ht=np.array([h[(int(e),1)] for e in mod['t_eids']])
fixed=set()
for s in ('N_LOWER_HOLE','N_UPPER_HOLE','N_RP'):
    for n in nsets[s]: fixed.update((2*ix[n],2*ix[n]+1))
free=np.array([k for k in range(2*len(nids)) if k not in fixed],dtype=np.int64); nf=len(free); npd=len(pidx)
def tip(arr):
    means={e:sum(float(arr[ix[n]]) for n in c)/len(c) for x in (quads,tris) for e,c in x.items()}
    return front.connected_elem_front_set(nodes,quads,tris,means)['tip_x_mm']
targets=[0.045236140991636376,0.045336140991636376,0.045436140991636376,0.045536140991636376,0.045636140991636376]
out={'source':'authenticated Hold; manual review relay has no verified outer bridge receipt','pbs_submissions':0,'targets_mm':targets,'steps':[],'status':'RUNNING'}
path=ev/'continuity_1427382_five_substeps.json'
def save(): path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
previous_target=0.045136140991636375; previous_rf=3.0367920504152033; previous_energy=0.08230858190058982
start=time.monotonic()
try:
    for index,target in enumerate(targets,1):
        lb=d.copy(); before_tip=tip(d); previous_hq=hq.copy(); previous_ht=ht.copy()
        for n in nsets['N_UPPER_HOLE']: u[ix[n],1]=target
        u[ix[int(nsets['N_RP'][0])],1]=target
        step={'step':index,'target_u2_mm':target,'iterations':[],'status':'RUNNING'}; out['steps'].append(step); save()
        def assemble(uu,dd,ll,jac): return gf._assemble_monolithic(mod,uu,dd,ll,lb,previous_hq,previous_ht,free,pidx,include_kdu=jac)
        for it in range(1,41):
            r,J,ru,rd,phi=assemble(u,d,lam,True); norm=float(np.max(np.abs(r)))
            row={'iteration':it,'residual_inf':norm,'trials':[]}; step['iterations'].append(row); save()
            print('STEP',index,'ITER',it,'RESIDUAL',norm,flush=True)
            if norm<1e-12: step['status']='CONVERGED'; break
            delta=spla.spsolve(J,-r)
            if not np.all(np.isfinite(delta)): step['status']='FAIL_NONFINITE_NEWTON_STEP'; break
            accepted=False
            for halves in range(9):
                alpha=2.0**(-halves); ut=u.copy(); dt=d.copy(); lt=lam.copy()
                ut.ravel()[free]+=alpha*delta[:nf]; dt[pidx]+=alpha*delta[nf:nf+npd]; lt[pidx]+=alpha*delta[nf+npd:]
                rt,_,_,_,_=assemble(ut,dt,lt,False); trial=float(np.max(np.abs(rt)))
                row['trials'].append({'halvings':halves,'alpha':alpha,'residual_inf':trial if np.isfinite(trial) else None})
                if np.isfinite(trial) and (trial<norm or trial<1e-12):
                    u,d,lam=ut,dt,lt; row['accepted_alpha']=alpha; accepted=True; break
            save()
            if not accepted: step['status']='FAIL_LINE_SEARCH_NO_DECREASE'; break
        else: step['status']='FAIL_NEWTON_ITERATION_LIMIT'
        if step['status']!='CONVERGED': out['status']=step['status']; break
        r,_,ru,rd,phi=assemble(u,d,lam,False)
        rf={int(n):(0.0,0.0) for n in nids}
        for n in nsets['N_LOWER_HOLE']: rf[n]=(float(ru[2*ix[n]]),float(ru[2*ix[n]+1]))
        for n in nsets['N_UPPER_HOLE']: rf[n]=(float(ru[2*ix[n]]),0.0)
        rf2=sum(float(ru[2*ix[n]+1]) for n in nsets['N_UPPER_HOLE']); rf[int(nsets['N_RP'][0])]=(0.0,rf2)
        hq_new,ht_new=gf._update_h_trial(mod,u,previous_hq,previous_ht); hnew={}
        for i,e in enumerate(mod['q_eids']):
            for g in range(1,5): hnew[(int(e),g)]=float(hq_new[i,g-1])
        for i,e in enumerate(mod['t_eids']): hnew[(int(e),1)]=float(ht_new[i])
        ud={n:u[ix[n]].tolist() for n in nids}; dd={n:float(d[ix[n]]) for n in mod['phase_nids']}; ld={n:float(lam[ix[n]]) for n in mod['phase_nids']}; lbmap={n:float(lb[ix[n]]) for n in mod['phase_nids']}; upper={n:1.0 for n in mod['phase_nids']}
        audit=v.sl.audit_full_geometry_case3_increment(nodes,quads,tris,nsets,v.pr.PROPS_MAT,ud,rf,dd,ld,hnew,lbmap,upper,d_prev_by_nid=lbmap,pen_c=1.0)
        after_tip=tip(d); growth=d[pidx]-lb[pidx]
        step.update(seven_residuals=qa.compact_7res(audit),rf2_kN=rf2,max_damage_increase=float(np.max(growth)),min_damage_increase=float(np.min(growth)),front_before_mm=before_tip,front_after_mm=after_tip,front_advance_mm=after_tip-before_tip,history_min_increase=float(min(np.min(hq_new-previous_hq),np.min(ht_new-previous_ht))),energy_change_kNmm=float(audit['e_total_kNmm']-previous_energy),signed_rp_work_kNmm=float(.5*(previous_rf+rf2)*(target-previous_target)))
        step['energy_defect_kNmm']=step['signed_rp_work_kNmm']-step['energy_change_kNmm']
        step['qualification']='RP trapezoidal work assumes no other work channels; equilibrium is not proof of stability.'
        if not audit['pass'] or step['min_damage_increase'] < -1e-7 or step['history_min_increase'] < -1e-7: step['status']='FAIL_AUDIT'; out['status']='FAIL_AUDIT'; break
        if step['max_damage_increase']>0.1 or step['front_advance_mm']>0.1: step['status']='FAIL_DISCONTINUITY_FLAG'; out['status']='FAIL_DISCONTINUITY_FLAG'; break
        np.savez_compressed(ev/('continuity_1427382_step_%02d.npz'%index),all_nids=np.array(nids),u=u,d=d,lam=lam,hq=hq_new,ht=ht_new)
        hq,ht=hq_new,ht_new; previous_target=target; previous_rf=rf2; previous_energy=audit['e_total_kNmm']; save()
    else:
        single=np.load(ev/'damped_monolithic_1427382_candidate.npz')
        assert np.array_equal(single['all_nids'],nids)
        prior=json.loads((ev/'damped_monolithic_1427382_feasibility.json').read_text(encoding='utf-8'))
        diff=float(np.max(np.abs(d[pidx]-single['d'][pidx])))
        out['endpoint_comparison']={'rf2_difference_kN':float(previous_rf-prior['rf2_kN']),'max_nodal_damage_difference':diff,'front_position_difference_mm':float(tip(d)-tip(single['d'])),'same_branch_supported_by_damage_tolerance':diff<=0.05}
        out['status']='FIVE_STEPS_CONVERGED_PENDING_REVIEW'
except Exception as exc:
    out['status']='EXCEPTION'; out['error']=repr(exc); raise
finally:
    out['elapsed_seconds']=time.monotonic()-start; save(); print('RESULT',out['status'],flush=True)
