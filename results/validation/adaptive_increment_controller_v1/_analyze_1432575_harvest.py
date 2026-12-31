import csv,json,math
from pathlib import Path
H=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1\harvest_1432575_20261231")
hist=json.loads((H/'full_history.json').read_text())['rows']
# RF-U files
curves={}
for p in sorted((H/'attempt_rfu').glob('*.csv')):
 rows=list(csv.DictReader(p.open())); pts=[(float(r['u2_mm']),float(r['rf2_kN']),int(r['step']),int(r['increment'])) for r in rows]; curves[p.stem]=pts
allmax=max((rf,aid,u) for aid,pts in curves.items() for u,rf,_,_ in pts)
print('ALL_SOLVER_MAX',allmax)
# accepted only complete solver max
acc_ids=[r['attempt_id'] for r in hist if r.get('kind')=='CYCLE_ATTEMPT' and r.get('accepted')]
rej_ids=[r['attempt_id'] for r in hist if r.get('kind')=='CYCLE_ATTEMPT' and not r.get('accepted')]
print('ACC_IDS',acc_ids); print('REJ_IDS',rej_ids)
for aid in acc_ids+rej_ids:
 pts=curves.get(aid,[])
 if not pts: print(aid,'NO_CURVE'); continue
 mx=max(pts,key=lambda x:x[1]); print(aid,'n',len(pts),'max',mx,'first',pts[0],'last',pts[-1])
# accepted endpoints
acc=[r for r in hist if r.get('kind')=='CYCLE_ATTEMPT' and r.get('accepted')]
print('ENDPOINT_MAX',max((r['rf2_end_kN'],r['attempt_id'],r['u2_end_mm']) for r in acc))
print('ENDPOINT_MIN',min((r['rf2_end_kN'],r['attempt_id'],r['u2_end_mm']) for r in acc))
fixed_peak=0.54471624
# complete peak accepted solver only and all attempts
acc_max=max(rf for aid in acc_ids for u,rf,_,_ in curves.get(aid,[]))
all_max=max(rf for aid in curves for u,rf,_,_ in curves[aid])
print('PEAK_ACC_SOLVER',acc_max,'err_pct',(acc_max-fixed_peak)/fixed_peak*100)
print('PEAK_ALL_ATTEMPTS',all_max,'err_pct',(all_max-fixed_peak)/fixed_peak*100)
# accepted concatenated curve with initial (0,0)
concat=[]; prev_u=0.0; prev_rf=0.0
for aid in acc_ids:
 for u,rf,st,inc in curves[aid]:
  concat.append((u,rf,aid,st,inc))
# write concat csv
with (H/'accepted_solver_rfu_concat.csv').open('w',newline='') as f:
 w=csv.writer(f); w.writerow(['attempt_id','step','increment','u2_mm','rf2_kN']); w.writerows(concat)
print('CONCAT_N',len(concat),'unique_u',len(set(x[0] for x in concat)),'u_max',max(x[0] for x in concat),'rf_max',max(x[1] for x in concat))
# accepted full_history fields and predictive summary
for r in acc:
 pc=r.get('predictive_context') or {}
 print('CYC',r['cycle'],r['attempt_id'],'elems',r.get('elems'),'u2',r.get('u2_end_mm'),'rf2',r.get('rf2_end_kN'),'adv',r.get('advance_mm'),'local_patch',r.get('coverage_local_patch_level'),'pc_keys',list(pc.keys()))
 print('  pc', {k:v for k,v in pc.items() if k not in ['components','active_components'] and not isinstance(v,(dict,list))})
 print('  adaptive', pc.get('adaptive_advance'))
 print('  pred', {k:v for k,v in pc.items() if 'ext' in k or 'capsule' in k or 'disc' in k or 'zone' in k or 'kind' in k})
# cost
cost=json.loads((H/'cost_accounting.json').read_text())['totals']; print('COST',cost)
rej_share=100*cost['rejected_solver_wall_sec']/cost['total_solver_wall_sec_incl_rejected']; print('REJECT_SHARE_PCT',rej_share)
# prepare meta keys final
pm=json.loads((H/'accepted_prepare_meta.json').read_text()); print('PREP_KEYS',list(pm.keys()))
print('PREP_ZONES',json.dumps({k:pm.get(k) for k in pm if any(s in k.lower() for s in ['zone','predict','adaptive','capsule','disc','mesh'])},default=str)[:2500])
