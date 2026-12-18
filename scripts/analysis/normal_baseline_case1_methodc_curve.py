"""Extract accepted Case 1 donor and completed cycle RP histories, read-only."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]
MAIN=Path(r'D:\Master thesis\Adaptive remeshing')
SRC=ROOT/'results/validation/cross_benchmark_resolution_v2/audit_g0_r1_1429277_seven_groups.py'
s=importlib.util.spec_from_file_location('reference_dat_parser',SRC)
parser=importlib.util.module_from_spec(s);s.loader.exec_module(parser)
OUT=ROOT/'project_coordination/NORMAL_BASELINES_C1_METHODC_FULL_HISTORY_20261218.csv'
META=OUT.with_suffix('.json')

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest().upper()

def read(dat,sta,limit=None):
    before=(sha(dat),sha(sta))
    records=parser.parse_dat_increments(dat)
    accepted=set()
    for line in sta.read_text(encoding='utf-8',errors='replace').splitlines():
        m=re.match(r'^\s*(\d+)\s+(\d+)\s+(\d+)(U?)\s+',line)
        if m and not m.group(4): accepted.add((int(m.group(1)),int(m.group(2))))
    rows=[(k,v['rp']) for k,v in records.items() if v['rp'] and k in accepted and (limit is None or k<=(1,limit))]
    if not rows or before!=(sha(dat),sha(sta)): raise RuntimeError('Empty or changing evidence: '+str(dat))
    return rows,before

def main():
    if OUT.exists() or META.exists(): raise RuntimeError('Preserve existing curve')
    rows=[{'u2_mm':0.,'rf2_kn':0.,'source':'origin','step':0,'increment':0}]; evidence=[]
    d=ROOT/'models/pandey_kumar_mode1/normal_baseline_20261217/case1_matched/donor_1429623'
    rr,hh=read(d/'donor.dat',d/'donor.sta',288)
    for k,v in rr: rows.append({'u2_mm':v['u2'],'rf2_kn':v['rf2'],'source':'1429623 donor through inc288','step':k[0],'increment':k[1]})
    evidence.append({'source':'1429623 donor','dat_sha256':hh[0],'sta_sha256':hh[1],'accepted_states':len(rr),'cutoff':'Step-1 inc 288'})
    for i in range(1,9):
        metrics=MAIN/f'results/validation/adaptive_increment_controller_v1/C1_C{i:02d}_CYCLE_METRICS.json'
        metric=json.loads(metrics.read_text(encoding='utf-8-sig'))
        if metric.get('gate')!='PASS' or not metric.get('sta_completed_successfully'): raise RuntimeError('Cycle not accepted '+str(metrics))
        name=metric['pbs_job_id'].split('.')[0]; folder=MAIN/'scratchpad/c2_nols_ev'/('ev_'+name)
        dats=list(folder.glob('*.dat')); stas=list(folder.glob('*.sta'))
        if len(dats)!=1 or len(stas)!=1: raise RuntimeError('Missing or ambiguous DAT/STA '+str(folder))
        rr,hh=read(dats[0],stas[0])
        last=rr[-1][1]
        if abs(last['u2']-metric['u2_end_mm'])>1e-7 or abs(last['rf2']-metric['rf2_end_kN'])>1e-6: raise RuntimeError('Cycle endpoint mismatch '+name)
        for k,v in rr: rows.append({'u2_mm':v['u2'],'rf2_kn':v['rf2'],'source':f'C{i:02d} {name}','step':k[0],'increment':k[1]})
        evidence.append({'source':name,'metrics_sha256':sha(metrics),'dat_sha256':hh[0],'sta_sha256':hh[1],'accepted_states':len(rr),'gate':'PASS'})
    with OUT.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=['u2_mm','rf2_kn','source','step','increment']);w.writeheader();w.writerows(rows)
    peak=max(rows,key=lambda x:abs(x['rf2_kn']))
    META.write_text(json.dumps({'peak':peak,'terminal':rows[-1],'total_rows':len(rows),'evidence':evidence,'notes':['Donor truncated at inc288 before adaptive branch; holds retained in order','Cost ratio including remesh, transfer and rejected attempts is MISSING pending complete records','Cycle and donor inputs read-only; only accepted STA increments used','Normal benchmark pending']},indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'peak':peak,'terminal':rows[-1],'total_rows':len(rows)}))

if __name__=='__main__':main()
