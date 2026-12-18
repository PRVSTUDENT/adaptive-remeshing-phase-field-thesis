"""Prepare unqualified F1852 Method A R3 DC and dependent solve manifests."""
import hashlib
import json
from pathlib import Path
import sys
root=Path(__file__).resolve().parents[2]
template=root/'scripts/analysis/normal_baseline_r3_packages.py'
source=template.read_text(encoding='utf-8')
old="BASE / 'benchmark_candidates' / case"
assert source.count(old)==1
source=source.replace(old,"BASE / 'method_a_r3' / ('case' + case[-1]) / 'candidate'")
ns={'__file__':str(template),'__name__':'method_a_other_packages'}
exec(compile(source,str(template),'exec'),ns)
sys.argv=[sys.argv[0],'methoda2','methoda3','methoda4']
ns['main']()
for case in (2,3,4):
    base=root/f'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case{case}/candidate'
    summary=json.loads((base/'PACKAGE_SUMMARY.json').read_text(encoding='utf-8'))
    purpose=f'F1852 Case {case} unchanged adapted mesh, R3 UEL, R2 donor ramp plus fixed-mesh continuation; geometry difference disclosed, severance unproven.'
    dc=None
    for kind in ('dc','solve'):
        path=next((base/kind).glob('*_MANIFEST.json'))
        man=json.loads(path.read_text(encoding='utf-8')); man['purpose']=man['jobs'][0]['purpose']=purpose
        if kind=='solve': man['predecessor_dc_manifest_sha256']=dc
        path.write_text(json.dumps(man,indent=2)+'\n',encoding='utf-8',newline='\n')
        digest=hashlib.sha256(path.read_bytes()).hexdigest(); summary['stages'][kind]['sha256']=digest
        if kind=='dc': dc=digest
    (base/'PACKAGE_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8',newline='\n')
