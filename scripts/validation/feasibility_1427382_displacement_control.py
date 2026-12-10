"""One bounded serial offline displacement-control feasibility sequence, zero PBS."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import json
import time
from pathlib import Path
import numpy as np
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v

ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
text=(ev/'hold_committed_snapshot_raw.txt').read_text(encoding='utf-8-sig')
snap=json.loads(text.split('JSON_BEGIN',1)[1].split('JSON_END',1)[0])
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
model=v.pr.build_sparse_model(m['nodes'],m['quads'],m['tris'],m['nsets'],v.pr.PROPS_MAT)
nids=model['all_nids']; pidx=model['phase_idx']; index=model['nid_to_idx']
d=np.zeros(len(nids));
for n,x in snap['nodes'].items(): d[index[int(n)]]=float(x[1])
h={(int(x[0]),int(x[1])):float(x[3]) for x in snap['gps']}
assert len(h)==42410 and len(snap['nodes'])==11792
base=0.045136140991636375
targets=[base+0.0005,base+0.0010,0.046260306291636376,0.047260306291636376,0.048300448691636376]
out={'strategy':'monotonic physical displacement; staggered PDAS; previous accepted nodal damage is the lower bound and previous accepted physical GP history is the sole history input','starting_state':'1427382 Step-1 Hold increment 1, exact committed UEL snapshot; no later states','targets_mm':targets,'max_staggered_iterations_per_step':40,'staggered_tolerance':1e-10,'pbs_submissions':0,'steps':[],'status':'RUNNING'}
out_path=ev/'displacement_control_offline_feasibility.json'
def save(): out_path.write_text(json.dumps(out,indent=2,allow_nan=False)+'\n',encoding='utf-8')
save(); previous_rf=3.0367920504152033; previous_u=base; work=0.0
try:
    for step,target in enumerate(targets,1):
        started=time.monotonic(); lb=d.copy(); previous_h=h.copy()
        r=v.pr.solve_coupled_at_u2(model,lb,previous_h,target,previous_rf,d_start=d,freeze_d=False,max_stag=40,tol_dd=1e-10)
        last=r['final']; delta=float(np.min(r['d'][pidx]-lb[pidx]))
        row={'step':step,'target_u2_mm':target,'elapsed_seconds':time.monotonic()-started,'iterations':len(r['history']),'trace':r['history'],'min_damage_minus_previous':delta,'history_min_change':min(r['h_new'][k]-previous_h[k] for k in previous_h),'final':last}
        ok=(last['dd_max']<1e-10 and delta>=-1e-7 and row['history_min_change']>=-1e-7 and last['stat_inf_kNmm']<=1e-6 and last['phi_inf_kNmm']<=1e-6 and last['ru_free_max_kN']<=1e-7 and last['mpc_err_mm']<=1e-7)
        row['status']='PASS_OFFLINE_CHECKS' if ok else 'STOP_NOT_QUALIFIED'
        work+=0.5*(previous_rf+last['rf2_kN'])*(target-previous_u); row['signed_work_since_hold_kNmm']=work
        out['steps'].append(row); save(); print('STEP',step,row['status'],'u2',target,'rf2',last['rf2_kN'],'dd',last['dd_max'],flush=True)
        if not ok: out['status']='STOP_NOT_QUALIFIED'; break
        d=r['d'].copy(); h=r['h_new'].copy(); previous_rf=last['rf2_kN']; previous_u=target
        np.savez_compressed(ev/('offline_displacement_step_%02d.npz'%step),all_nids=np.array(nids),u=r['u'],d=d,gp_eids=np.array([k[0] for k in h]),gp_kpts=np.array([k[1] for k in h]),h=np.array(list(h.values())))
    else: out['status']='COMPLETED_OFFLINE_SEQUENCE'
except Exception as exc:
    out['status']='EXCEPTION'; out['error']=repr(exc); save(); raise
save()
