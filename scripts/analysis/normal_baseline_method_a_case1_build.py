"""Build an unqualified R3 Case 1 candidate on the unchanged F1852 mesh."""
import hashlib
import json
from pathlib import Path

root=Path(__file__).resolve().parents[2]
template=root/'scripts/analysis/normal_baseline_case1_matched_build.py'
source=template.read_text(encoding='utf-8')
replacements={
    "BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/case1_matched'":
    "BASE = ROOT / 'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case1'",
    "SOURCE = BASE / 'source/PK_COST_CASE1_NORMAL.inp'":
    "SOURCE = ROOT / 'models/pandey_kumar_mode1/286_f1859_four_benchmark_reference_comparison/job2_adaptive_case1/PK_F1859_J2_C1.inp'",
    "assert sha(SOURCE)=='7f852d7a7e6a1568e0fd7015c2196bbeadc0cd6658255fc12dd7912ab4382f0f'":
    "assert sha(SOURCE)=='b2ca3ff2891d667b0e3fb5a77de54739878f7bcdf7409130e5b2f6796d7a7f18'",
    "assert original.count(prop+'30056.0')==4 and donor.count(prop+'2906.0')==4":
    "assert original.count('0.0075, 0.0027, 210.0, 0.30, 1.0e-07, 20193.0')==4 and donor.count(prop+'2906.0')==4",
    "assert (nn,ne)==(26958,30056)": "assert (nn,ne)==(20223,20193)",
    "assert widths and max(widths)<=.00375*(1+1e-8)": "assert widths",
    "'crack_band_definition':'centroid x in [0.5,1], |y-0.5|<=0.0075 mm'":
    "'crack_band_definition':'F1852 mesh diagnostic only; not a highly refined reference qualification'",
}
for old,new in replacements.items():
    if source.count(old)!=1: raise RuntimeError('Unexpected template: '+old)
    source=source.replace(old,new)
ns={'__file__':str(template),'__name__':'method_a_case1'}
exec(compile(source,str(template),'exec'),ns)
ns['main']()
p=root/'models/pandey_kumar_mode1/normal_baseline_20261217/method_a_r3/case1/candidate/CANDIDATE_AUDIT.json'
audit=json.loads(p.read_text(encoding='utf-8'))
audit['case']='methoda1'
audit['physical_mesh_source']='models/pandey_kumar_mode1/282_f1852_driver_selection/case1/PK_ADAPT_CASE_1_PHYS.inp'
audit['physical_mesh_sha256']='1AEAF9000153193B6A9CEBCD07F55F5E0B4768B672C048216A168364DAFFF379'
audit['limitations'] += ['Method A one-shot mesh uses full historical damage envelope; not an online-causal adaptive simulation',
                         'Historical static controls replaced by reviewed donor ramp and fixed continuation; scientific review pending']
p.write_text(json.dumps(audit,indent=2)+'\n',encoding='utf-8')
