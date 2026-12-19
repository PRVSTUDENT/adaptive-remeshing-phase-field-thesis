"""Create a conservative normal/Method A/Method C comparison from harvested curves.

Input is a JSON object with `cases` keyed by case number. Each workflow entry
(`normal`, `method_a`, `method_c`) may declare curve, status, physical_elements,
and complete_total_wall_seconds. Only status=complete permits error metrics.
Case-specific provenance, geometry and scientific gate caveats belong in `notes`.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('curve_compare',ROOT/'scripts/analysis/normal_baseline_case1_curve_compare.py')
curves=importlib.util.module_from_spec(spec);spec.loader.exec_module(curves)

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest().upper()

def summarize(specification):
    out={}
    for case,entries in specification['cases'].items():
        rows={}
        for name in ('normal','method_a','method_c'):
            item=entries.get(name,{})
            row={'status':item.get('status','MISSING'),'elements':item.get('physical_elements'),
                 'complete_total_wall_seconds':item.get('complete_total_wall_seconds'),
                 'peak':None,'terminal':None,'curve_sha256':None,'notes':item.get('notes',[])}
            if item.get('curve'):
                path=Path(item['curve'])
                with path.open(newline='',encoding='utf-8-sig') as f:
                    pts=[(float(r['u2_mm']),float(r['rf2_kn'])) for r in csv.DictReader(f)]
                if not pts: raise ValueError(f'Empty curve: {path}')
                peak=max(pts,key=lambda v:abs(v[1]));last=pts[-1]
                row.update(peak={'u2_mm':peak[0],'rf2_kn':peak[1]},terminal={'u2_mm':last[0],'rf2_kn':last[1]},curve_sha256=sha(path))
            rows[name]=row
        for name in ('method_a','method_c'):
            ref,other=entries.get('normal',{}),entries.get(name,{})
            comp={'peak_error_percent':None,'normalized_l2_error_percent':None,'cost_ratio':None,'reason':'MISSING comparable complete curves'}
            if all(x.get('status')=='complete' and x.get('curve') for x in (ref,other)):
                try:
                    result=curves.compare(Path(ref['curve']),Path(other['curve']))
                    comp.update(peak_error_percent=result['peak_error_percent'],normalized_l2_error_percent=result['normalized_l2_error_percent'],
                                common_u2_interval_mm=result['common_u2_interval_mm'],reason='Complete curves; common monotonic displacement range only')
                except ValueError as exc: comp['reason']='Cannot compare curves: '+str(exc)
            r,o=ref.get('complete_total_wall_seconds'),other.get('complete_total_wall_seconds')
            if isinstance(r,(int,float)) and isinstance(o,(int,float)) and r>0 and o>=0: comp['cost_ratio']=o/r
            rows[name]['vs_normal']=comp
        out[case]=rows
    return {'cases':out,'model_used':'Antigravity (Gemini) (comparison executed in this session); prior harvests by commandcode-deepseek-v4.1-flash; benchmark packages authored earlier by Codex GPT-6 (exact variant not exposed)',
      'uel_disclosure':'Normal and Method A EXP_V5_R3 capacity-only from R2 plus authorized anchors; R2/R3 parity passed. Method C R2 where identified.',
      'limitations':['Cost ratio requires complete measured total costs including remesh/transfer/rejected attempts.',
                     'Geometry differences and post-breach results require explicit scientific caveats.',
                     'Case 3 paper-peak reproduction remains unverified.'], 'master_goal_status':'OPEN'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('input',type=Path);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists(): raise ValueError('Refuse to overwrite existing comparison')
    a.output.write_text(json.dumps(summarize(json.loads(a.input.read_text(encoding='utf-8'))),indent=2,allow_nan=False)+'\n',encoding='utf-8')
if __name__=='__main__':main()
