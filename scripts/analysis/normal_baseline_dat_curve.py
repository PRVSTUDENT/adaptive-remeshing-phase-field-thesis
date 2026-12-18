"""Extract printed reference-point reactions, preserving solver increment order."""
import csv, hashlib, importlib.util, json, re, sys
from pathlib import Path
root = Path(__file__).resolve().parents[2]
source = root/'results/validation/cross_benchmark_resolution_v2/audit_g0_r1_1429277_seven_groups.py'
spec=importlib.util.spec_from_file_location('reference_dat_parser',source)
module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
dat, output, meta, sta = map(Path, sys.argv[1:5])
records=module.parse_dat_increments(dat)
accepted=set()
for line in sta.read_text(encoding='utf-8',errors='replace').splitlines():
    m=re.match(r'^\s*(\d+)\s+(\d+)\s+(\d+)(U?)\s+',line)
    if m and not m.group(4): accepted.add((int(m.group(1)),int(m.group(2))))
rows=[{'step':k[0],'increment':k[1],**v['rp']} for k,v in records.items() if v['rp'] and k in accepted]
if not rows: raise ValueError('No printed reference-point results in DAT')
with output.open('w',newline='',encoding='utf-8') as f:
    w=csv.writer(f); w.writerow(['u2_mm','rf2_kn','step','increment']); w.writerow([0,0,0,0])
    for r in rows: w.writerow([r['u2'],r['rf2'],r['step'],r['increment']])
peak=max(rows,key=lambda x:abs(x['rf2']))
result={'source_sha256':hashlib.sha256(dat.read_bytes()).hexdigest().upper(),'status_sha256':hashlib.sha256(sta.read_bytes()).hexdigest().upper(),'printed_accepted_states':len(rows),'peak':peak,'terminal':rows[-1],'status':sys.argv[5] if len(sys.argv)>5 else 'PARTIAL_SOLVER_FAILURE','crack_path':'MISSING','note':'Accepted increments cross-checked against STA. DAT printed precision; completion and crack path not inferred.'}
meta.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result))
