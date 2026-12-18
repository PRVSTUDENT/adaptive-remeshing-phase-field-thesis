"""Prepare a disclosed latest-segment L2 alignment for the Case 2 join only."""
import csv
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'project_coordination/NORMAL_BASELINES_C2_METHODC_FULL_HISTORY_20261218.csv'
OUT=ROOT/'project_coordination/NORMAL_BASELINES_C2_METHODC_L2_ALIGNED_20261218.csv'
META=OUT.with_suffix('.json')
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest().upper()
def main():
    if OUT.exists() or META.exists():raise ValueError('Preserve existing alignment')
    rows=list(csv.DictReader(SRC.open(newline='',encoding='utf-8-sig')))
    indexes=[i for i,r in enumerate(rows) if r['source'].startswith('C01 ')]
    if not indexes:raise ValueError('Missing C01')
    i=indexes[0]; donor,cycle=rows[i-1],rows[i]
    if not donor['source'].startswith('1429595 donor') or donor['step']!='1' or donor['increment']!='190':raise ValueError('Unexpected donor cutoff')
    drop=float(cycle['u2_mm'])-float(donor['u2_mm'])
    if not (-5e-7 < drop < 0):raise ValueError('Unexpected donor/C01 offset')
    aligned=rows[:i-1]+rows[i:]
    for a,b in zip(aligned,aligned[1:]):
        if float(b['u2_mm'])<float(a['u2_mm'])-1e-10:raise ValueError('Further displacement reversal requires separate review')
    with OUT.open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(aligned)
    meta={'source_sha256':sha(SRC),'aligned_sha256':sha(OUT),'excluded_row':donor,'next_row':cycle,
          'donor_to_cycle_delta_u2_mm':drop,'kept_rows':len(aligned),
          'limitation':'Latest-segment L2 alignment drops the observed donor endpoint to avoid a 4.286e-7 mm backward transition; linear comparison interpolates across the remaining small gap. Full raw history retains the actual donor point.',
          'scientific_status':'C06 hold RF2 gate breach: downstream results are not gate-qualified.',
          'uel':'Method C R2; comparator uses EXP_V5_R3 capacity-only from R2 plus authorized anchors; parity passed',
          'model_used':'Codex GPT-6 (exact variant not exposed)','master_goal_status':'OPEN'}
    META.write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8');print(json.dumps(meta,indent=2))
if __name__=='__main__':main()
