"""Prepare one uniquely named R3 F1852 Case 1 datacheck and dependent solve."""
import hashlib
import json
from pathlib import Path
import sys

root=Path(__file__).resolve().parents[2]
template=root/'scripts/analysis/normal_baseline_r3_packages.py'
source=template.read_text(encoding='utf-8')
replacements={"BASE / 'benchmark_candidates' / case":"BASE / 'method_a_r3' / 'case1' / 'candidate'",
              "deck = f'PK_NORMAL_R3_{case.upper()}.inp'":"deck = 'PK_NORMAL_R3_CASE1.inp'"}
for old,new in replacements.items():
    if source.count(old)!=1: raise RuntimeError('Unexpected template '+old)
    source=source.replace(old,new)
ns={'__file__':str(template),'__name__':'method_a_packages'}
exec(compile(source,str(template),'exec'),ns)
sys.argv=[sys.argv[0],'methoda1']
ns['main']()
base=root/'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case1/candidate'
summary=json.loads((base/'PACKAGE_SUMMARY.json').read_text(encoding='utf-8'))
purpose='F1852 Case 1 unchanged 20193-element mesh, R3 UEL, donor ramp and hold plus fixed-mesh continuation; severance unproven.'
dc=None
for kind in ('dc','solve'):
    path=next((base/kind).glob('*_MANIFEST.json'))
    man=json.loads(path.read_text(encoding='utf-8'))
    man['purpose']=man['jobs'][0]['purpose']=purpose
    if kind=='solve': man['predecessor_dc_manifest_sha256']=dc
    path.write_text(json.dumps(man,indent=2)+'\n',encoding='utf-8',newline='\n')
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    summary['stages'][kind]['sha256']=digest
    if kind=='dc': dc=digest
(base/'PACKAGE_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8',newline='\n')
