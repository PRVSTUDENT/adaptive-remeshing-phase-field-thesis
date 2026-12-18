"""Read-only full Case 2 R2 donor-prefix and C01-C08 RP history; preserve gate breach."""
import csv
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
MAIN=Path(r'D:\Master thesis\Adaptive remeshing')
DONOR=Path(r'C:\Users\pruth\.gemini\antigravity-cli\brain\75c8a792-7876-4655-8103-85abfbbfd268\scratch\ckpt_audit_ev_r2\P1_CASE2_V4_R2_HOLD')
spec=importlib.util.spec_from_file_location('c1_history',ROOT/'scripts/analysis/normal_baseline_case1_methodc_curve.py')
c1=importlib.util.module_from_spec(spec);spec.loader.exec_module(c1)
OUT=ROOT/'project_coordination/NORMAL_BASELINES_C2_METHODC_FULL_HISTORY_20261218.csv'
META=OUT.with_suffix('.json')
def main():
    if OUT.exists() or META.exists(): raise RuntimeError('Preserve existing curve')
    rows=[{'u2_mm':0.,'rf2_kn':0.,'source':'origin','step':0,'increment':0}]; evidence=[]
    dat=list(DONOR.glob('*.dat'));sta=list(DONOR.glob('*.sta'))
    if len(dat)!=1 or len(sta)!=1: raise RuntimeError('Missing or ambiguous Case 2 donor')
    rr,hh=c1.read(dat[0],sta[0],190)
    if abs(rr[-1][1]['u2']-.0055014286)>1e-7: raise RuntimeError('Donor cutoff mismatch')
    for k,v in rr: rows.append({'u2_mm':v['u2'],'rf2_kn':v['rf2'],'source':'1429595 donor through inc190','step':k[0],'increment':k[1]})
    evidence.append({'source':'1429595 donor','dat_sha256':hh[0],'sta_sha256':hh[1],'accepted_states':len(rr),'cutoff':'Step-1 inc 190'})
    aggregate=MAIN/'results/validation/adaptive_increment_controller_v1/C2_R125_NOLS_CYCLE_METRICS.json'
    metric_data=json.loads(aggregate.read_text(encoding='utf-8-sig'))['cycles']
    for i in range(1,9):
        matches=[m for m in metric_data if m['cycle']==i]
        if len(matches)!=1: raise RuntimeError('Missing or ambiguous Case 2 metric '+str(i))
        metric=matches[0]
        if not metric.get('sta_completed_successfully') or metric.get('exit_status')!=0: raise RuntimeError('Cycle not completed '+str(i))
        name=metric['pbs_job_id'].split('.')[0];folder=Path(metric['ev_dir'])
        dat=list(folder.glob('*.dat'));sta=list(folder.glob('*.sta'))
        if len(dat)!=1 or len(sta)!=1: raise RuntimeError('Missing or ambiguous DAT/STA '+str(folder))
        rr,hh=c1.read(dat[0],sta[0]);last=rr[-1][1]
        if abs(last['u2']-metric['u2_end_mm'])>1e-7 or abs(last['rf2']-metric['rf2_end_kN'])>1e-6: raise RuntimeError('Cycle endpoint mismatch '+name)
        for k,v in rr: rows.append({'u2_mm':v['u2'],'rf2_kn':v['rf2'],'source':f'C{i:02d} {name}','step':k[0],'increment':k[1]})
        evidence.append({'source':name,'metrics_sha256':c1.sha(aggregate),'dat_sha256':hh[0],'sta_sha256':hh[1],
                         'accepted_states':len(rr),'gate':'BREACH' if i==6 else 'See aggregate metrics'})
    with OUT.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['u2_mm','rf2_kn','source','step','increment']);w.writeheader();w.writerows(rows)
    peak=max(rows,key=lambda x:abs(x['rf2_kn']))
    reversals=[{'from_source':a['source'],'to_source':b['source'],'from_u2_mm':a['u2_mm'],
                'to_u2_mm':b['u2_mm'],'delta_u2_mm':b['u2_mm']-a['u2_mm']}
               for a,b in zip(rows,rows[1:]) if b['u2_mm'] < a['u2_mm']-1e-10]
    META.write_text(json.dumps({'peak':peak,'terminal':rows[-1],'total_rows':len(rows),'evidence':evidence,
      'displacement_reversals':reversals,'continuous_monotonic_path':not bool(reversals),
      'notes':['Donor truncated at inc190 before adaptive branch; holds retained chronologically',
               'A small donor-to-cycle displacement mismatch is retained; no implicit L2 alignment',
               'C06 hold RF2 transfer jump exceeded its gate; later severance is not gate-qualified',
               'Source inputs read-only; accepted increments cross-checked against STA and cycle endpoints',
               'Full cost including remesh, transfer and rejected attempts is MISSING',
               'Method C R2; comparator uses EXP_V5_R3 capacity-only from R2 plus authorized anchors; parity passed',
               'Model Codex GPT-6 (exact variant not exposed); master OPEN']},indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'peak':peak,'terminal':rows[-1],'total_rows':len(rows)}))
if __name__=='__main__':main()
