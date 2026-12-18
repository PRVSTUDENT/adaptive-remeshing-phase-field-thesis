"""Select the source-documented donor prefixes for the Case 4 causal path."""
import csv
import hashlib
import json
from pathlib import Path
import re

ROOT=Path(__file__).resolve().parents[2]
MAIN=Path(r'D:\Master thesis\Adaptive remeshing')
SRC=ROOT/'project_coordination/NORMAL_BASELINES_C4_METHODC_FULL_HISTORY_20261218.csv'
OUT=ROOT/'project_coordination/NORMAL_BASELINES_C4_METHODC_CAUSAL_HISTORY_20261218.csv'
META=OUT.with_suffix('.json')
CUTOFFS={1:20,2:50,3:140,4:180,5:300}
BUILDERS={1:'build_c4_c02_r125_nols_package.py',2:'build_c4_c03_r125_nols_package.py',
          3:'build_c4_c04b_r125_nols_package.py',4:'build_c4_c05_r125_nols_package.py',
          5:'build_c4_c06_r125_nols_package.py'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest().upper()
def main():
    if OUT.exists() or META.exists():raise RuntimeError('Preserve existing branch evidence')
    builders={}
    for cycle,name in BUILDERS.items():
        path=MAIN/'results/validation/adaptive_increment_controller_v1'/name
        text=path.read_text(encoding='utf-8-sig')
        if not re.search(r'^DONOR_INC\s*=\s*'+str(CUTOFFS[cycle])+r'\s*$',text,re.M):raise ValueError('Donor cutoff mismatch '+str(path))
        builders[str(cycle)]={'path':str(path),'sha256':sha(path),'selected_step':2,'selected_increment':CUTOFFS[cycle]}
    rows=list(csv.DictReader(SRC.open(newline='',encoding='utf-8-sig')));kept=[];removed=[]
    for row in rows:
        match=re.match(r'C(\d\d) ',row['source'])
        if match and int(match.group(1)) in CUTOFFS and int(row['step'])==2 and int(row['increment'])>CUTOFFS[int(match.group(1))]:
            removed.append(row)
        else:kept.append(row)
    for cycle,cut in CUTOFFS.items():
        if sum(1 for r in kept if r['source'].startswith(f'C{cycle:02d} ') and int(r['step'])==2 and int(r['increment'])==cut)!=1:
            raise ValueError(f'Exact cutoff missing or duplicated: cycle {cycle}, increment {cut}')
    reversals=[]
    for a,b in zip(kept,kept[1:]):
        x,y=float(a['u2_mm']),float(b['u2_mm'])
        if y<x-1e-10:reversals.append({'from_source':a['source'],'to_source':b['source'],'delta_u2_mm':y-x})
    if reversals:raise ValueError('Documented cutoffs still produce reversals: '+repr(reversals))
    with OUT.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(kept)
    peak=max(kept,key=lambda r:abs(float(r['rf2_kn'])))
    meta={'source_sha256':sha(SRC),'causal_branch_sha256':sha(OUT),'cutoff_builders':builders,'kept_rows':len(kept),
          'excluded_abandoned_rows':len(removed),'peak':peak,'terminal':kept[-1],'remaining_reversals':reversals,
          'limitations':['Prefix selection follows builder-declared donor frames; failed/abandoned future segments remain in source CSV',
                         'Node/field transfer continuity and gates are as reported in source metrics',
                         'Repeated holds are retained; L2 comparison uses final value at each repeated displacement',
                         'Total adaptive cost including abandoned attempts remains MISSING'],
          'uel':'Method C R2; comparator uses EXP_V5_R3 capacity-only from R2 plus authorized anchors; parity passed',
          'model_used':'Codex GPT-6 (exact variant not exposed)','master_goal_status':'OPEN'}
    META.write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8');print(json.dumps({'peak':peak,'terminal':kept[-1],'kept':len(kept),'excluded':len(removed)}))
if __name__=='__main__':main()
