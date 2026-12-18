"""Register exact Case 1 candidate profiles in the isolated branch controller."""
from pathlib import Path
import re

root=Path(__file__).resolve().parents[2]
template=root/'scripts/analysis/normal_baseline_r3_register_case3.py'
source=template.read_text(encoding='utf-8')
replacements={
    "/benchmark_candidates_refined'": "/case1_matched'",
    "for case in ('case3',):": "for case in ('case1',):",
    "folder = BASE / case / kind": "folder = BASE / 'candidate' / kind",
    "case.capitalize() + 'r' + kind.capitalize()": "case.capitalize() + 'matched' + kind.capitalize()",
}
for old,new in replacements.items():
    if source.count(old)!=1: raise RuntimeError('Unexpected template '+old)
    source=source.replace(old,new)
submit=(root/'scripts/hpc/Submit-Mode1Batch.ps1').read_text(encoding='utf-8')
m=re.search(r"@\('NORMAL_BASELINE_R3_C2_C01_REG_DC_V1'[^\n]+?\)",submit)
old=re.search(r'    old = "@\(\'NORMAL_BASELINE_R3_C2_C01_REG_DC_V1\'.*?\)"',source)
if not m or not old: raise RuntimeError('R3 contract allowlist missing')
source=source[:old.start()]+'    old = '+repr(m.group(0))+source[old.end():]
ns={'__file__':str(template),'__name__':'case1_registration'}
exec(compile(source,str(template),'exec'),ns)
ns['main']()
