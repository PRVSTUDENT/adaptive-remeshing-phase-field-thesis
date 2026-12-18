"""Preserve measured partial Case 1 cost without inventing missing overhead."""
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]
MAIN=Path(r'D:\Master thesis\Adaptive remeshing')
OUT=ROOT/'project_coordination/NORMAL_BASELINES_C1_METHODC_COST_20261218.json'

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest().upper()
def seconds(text):
    h,m,s=map(int,text.split(':'));return h*3600+m*60+s

def main():
    if OUT.exists():raise RuntimeError('Preserve existing evidence')
    entries=[]
    for i in range(1,9):
        metrics=MAIN/f'results/validation/adaptive_increment_controller_v1/C1_C{i:02d}_CYCLE_METRICS.json'
        m=json.loads(metrics.read_text(encoding='utf-8-sig'))
        if m['gate']!='PASS':raise ValueError('Cycle not accepted')
        for typ,key,suffix,filename in [('solve','pbs_job_id','','qstat_xf_job.json'),('datacheck','dc_pbs_job_id','_dc','qstat_xf.json')]:
            job=m[key];source=MAIN/'scratchpad/c2_nols_ev'/('ev_'+job.split('.')[0]+suffix)/filename
            data=json.loads(source.read_text(encoding='utf-8-sig'))
            if data.get('job_state')!='F' or data.get('Exit_status')!=0:raise ValueError('Not successful terminal '+str(source))
            entries.append({'cycle':i,'kind':typ,'pbs_job_id':job,'pbs_walltime_s':seconds(data['resources_used']['walltime']),'pbs_cpu_s':seconds(data['resources_used']['cput']),'source_sha256':sha(source),'metrics_sha256':sha(metrics)})
    donor=ROOT/'models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v7_entryq/solve/evidence/1429623.mmaster02/qstat_xf_job.json'
    j=json.loads(donor.read_text(encoding='utf-8-sig'))
    if j.get('job_state')!='F' or j.get('Exit_status')!=0:raise ValueError('Donor not successful terminal')
    dc=ROOT/'models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r2_donor_v7_entryq/dc/evidence/1429620.mmaster02/qstat_xf_1429620.mmaster02.txt'
    text=dc.read_text(encoding='utf-8-sig'); wall=re.search(r'resources_used\.walltime\s*=\s*(\d+:\d+:\d+)',text)
    if not wall or not re.search(r'Exit_status\s*=\s*0\b',text):raise ValueError('Donor datacheck not verified')
    data={'cycle_entries':entries,'cycle_solve_walltime_s':sum(e['pbs_walltime_s'] for e in entries if e['kind']=='solve'),'cycle_datacheck_walltime_s':sum(e['pbs_walltime_s'] for e in entries if e['kind']=='datacheck'),'full_donor_walltime_s':seconds(j['resources_used']['walltime']),'donor_qstat_sha256':sha(donor),'donor_datacheck_walltime_s':seconds(wall.group(1)),'donor_datacheck_qstat_sha256':sha(dc),'partial_walltime_note':'Includes entire donor, even though only first 288 increments fed adaptive branch; not an allocation to that prefix. No double-counting claimed for missing preparation.','missing':['earlier preparation scope','remesh/transfer walltime for each cycle','rejected attempts and their accounting','matched normal complete walltime','comparable full cost ratio']}
    OUT.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in data.items() if k!='cycle_entries'}))

if __name__=='__main__':main()
