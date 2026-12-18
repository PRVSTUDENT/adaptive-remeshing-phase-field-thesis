"""Read-only full accepted Case 4 R2 donor-prefix and C01-C06 RP history."""
import csv
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
MAIN=Path(r'D:\Master thesis\Adaptive remeshing')
spec=importlib.util.spec_from_file_location('c1_history',ROOT/'scripts/analysis/normal_baseline_case1_methodc_curve.py')
c1=importlib.util.module_from_spec(spec);spec.loader.exec_module(c1)
OUT=ROOT/'project_coordination/NORMAL_BASELINES_C4_METHODC_FULL_HISTORY_20261218.csv'
META=OUT.with_suffix('.json')
def main():
    if OUT.exists() or META.exists(): raise RuntimeError('Preserve existing curve')
    rows=[{'u2_mm':0.,'rf2_kn':0.,'source':'origin','step':0,'increment':0}]; evidence=[]
    d=MAIN/'scratchpad/c2_nols_ev/ev_1429962'
    dat=list(d.glob('*.dat'));sta=list(d.glob('*.sta'))
    if len(dat)!=1 or len(sta)!=1: raise RuntimeError('Missing or ambiguous Case 4 donor')
    rr,hh=c1.read(dat[0],sta[0],733)
    # C01 reports its target rounded to six decimal places, while DAT prints
    # the donor's actual displacement (0.0056496543 mm at increment 733).
    if abs(rr[-1][1]['u2']-.00565)>0.5e-6: raise RuntimeError('Donor cutoff mismatch')
    for k,v in rr: rows.append({'u2_mm':v['u2'],'rf2_kn':v['rf2'],'source':'1429962 donor through inc733','step':k[0],'increment':k[1]})
    evidence.append({'source':'1429962 donor','dat_sha256':hh[0],'sta_sha256':hh[1],'accepted_states':len(rr),'cutoff':'Step-1 inc 733'})
    aggregate=MAIN/'results/validation/adaptive_increment_controller_v1/C4_R125_NOLS_CYCLE_METRICS.json'
    metric_data=json.loads(aggregate.read_text(encoding='utf-8-sig'))['accepted_cycles']
    for i in range(1,7):
        path=aggregate
        matches=[m for m in metric_data if m['cycle']==i]
        if len(matches)!=1: raise RuntimeError('Missing or ambiguous Case 4 metric '+str(i))
        metric=matches[0]
        if metric.get('gate')!='PASS' or not metric.get('sta_completed_successfully'): raise RuntimeError('Cycle not accepted '+str(path))
        name=metric['pbs_job_id'].split('.')[0]; folder=MAIN/'scratchpad/c2_nols_ev'/('ev_'+name)
        dat=list(folder.glob('*.dat'));sta=list(folder.glob('*.sta'))
        if len(dat)!=1 or len(sta)!=1: raise RuntimeError('Missing or ambiguous DAT/STA '+str(folder))
        rr,hh=c1.read(dat[0],sta[0]);last=rr[-1][1]
        if abs(last['u2']-metric['u2_end_mm'])>1e-7 or abs(last['rf2']-metric['rf2_end_kN'])>1e-6: raise RuntimeError('Cycle endpoint mismatch '+name)
        for k,v in rr: rows.append({'u2_mm':v['u2'],'rf2_kn':v['rf2'],'source':f'C{i:02d} {name}','step':k[0],'increment':k[1]})
        evidence.append({'source':name,'metrics_sha256':c1.sha(path),'dat_sha256':hh[0],'sta_sha256':hh[1],'accepted_states':len(rr),'gate':'PASS'})
    with OUT.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['u2_mm','rf2_kn','source','step','increment']);w.writeheader();w.writerows(rows)
    peak=max(rows,key=lambda x:abs(x['rf2_kn']))
    reversals=[{'from_source':a['source'],'to_source':b['source'],'from_u2_mm':a['u2_mm'],
                'to_u2_mm':b['u2_mm'],'delta_u2_mm':b['u2_mm']-a['u2_mm']}
               for a,b in zip(rows,rows[1:]) if b['u2_mm'] < a['u2_mm']-1e-10]
    META.write_text(json.dumps({'peak':peak,'terminal':rows[-1],'total_rows':len(rows),'evidence':evidence,
      'displacement_reversals':reversals,'continuous_monotonic_path':not bool(reversals),
      'notes':['Donor truncated at inc733 before adaptive branch; holds retained chronologically',
               'Cycle-to-cycle backward transitions occur; concatenation is not a continuous monotonic trajectory and naive L2 is invalid',
               'Source inputs are read-only; accepted increments cross-checked against STA and cycle endpoints',
               'Full cost including remesh, transfer and rejected attempts is MISSING',
               'Method C R2; comparator uses EXP_V5_R3 capacity-only from R2 plus authorized anchors; parity passed',
               'Model Codex GPT-6 (exact variant not exposed); master OPEN']},indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'peak':peak,'terminal':rows[-1],'total_rows':len(rows)}))
if __name__=='__main__':main()
