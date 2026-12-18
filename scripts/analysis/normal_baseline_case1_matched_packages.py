"""Package the matched Case 1 candidate via the established R3 generator."""
from pathlib import Path
import hashlib
import json
import sys

root=Path(__file__).resolve().parents[2]
template=root/'scripts/analysis/normal_baseline_r3_packages.py'
source=template.read_text(encoding='utf-8')
old="BASE / 'benchmark_candidates' / case"
new="BASE / 'case1_matched' / 'candidate'"
assert source.count(old)==1
source=source.replace(old,new)
ns={'__file__':str(template),'__name__':'case1_package'}
exec(compile(source,str(template),'exec'),ns)
sys.argv=[sys.argv[0],'case1']
ns['main']()
base=root/'models/pandey_kumar_mode1/normal_baseline_20261217/case1_matched/candidate'
purpose='Matched Case 1 refined fixed mesh, R3 capacity-only UEL, donor tabular ramp and hold, then static displacement continuation; severance unproven.'
summary=json.loads((base/'PACKAGE_SUMMARY.json').read_text(encoding='utf-8'))
dc_hash=None
for kind in ('dc','solve'):
    path=next((base/kind).glob('*_MANIFEST.json'))
    manifest=json.loads(path.read_text(encoding='utf-8'))
    manifest['purpose']=purpose
    manifest['jobs'][0]['purpose']=purpose
    if kind=='solve': manifest['predecessor_dc_manifest_sha256']=dc_hash
    path.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8',newline='\n')
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    summary['stages'][kind]['sha256']=digest
    if kind=='dc': dc_hash=digest
(base/'PACKAGE_SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8',newline='\n')
