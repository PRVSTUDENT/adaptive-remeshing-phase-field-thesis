"""Summarize FIL precision audit and independently cross-check reference-point U."""
import json
import hashlib
from pathlib import Path
ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
d=json.loads((ev/'gp_history_fil_1427382.json').read_text(encoding='utf-8')); rows=d['states']
t=(ev/'odb_reference_point_extraction_raw.txt').read_text(encoding='utf-8-sig'); odb=json.loads(t.split('JSON_BEGIN',1)[1].split('JSON_END',1)[0])
frames={(1 if name=='Step-1-Hold' else 2,int(x['increment'])):x for name,seq in odb['steps'].items() for x in seq if x['increment']>0}
assert len(rows)==len(frames)==451 and len({(x['step'],x['inc']) for x in rows})==451
errors=[abs(x['rp_u2_increment_mm']-frames[(x['step'],x['inc'])]['U'][1]) for x in rows]
riks=[x for x in rows if x['step']==2]
worst=max(rows,key=lambda x:x['max_abs_history_difference'])
out={'fil_sha256':'BDAAC01C8201142E4D253D135A996B7F0BF5882AD5F26E5C0D36DDEF4651F0F6','snapshot_sha256':'620A46D51FBFD53F8942CBC4CD5CA67AE4442A9104C2266F84235D825FC1EB1D','accepted_states':len(rows),'physical_gps_per_state':42410,'max_abs_history_update_difference':worst['max_abs_history_difference'],'worst_step':worst['step'],'worst_increment':worst['inc'],'max_abs_fil_odb_rp_increment_difference_mm':max(errors),'max_abs_fil_rp_minus_0p03_lpf_mm':max(abs(x['rp_u2_increment_mm']-.03*x['lpf_fil']) for x in riks),'qualification':'Paired original FIL D22.15 displacements and UEL lossless committed GP snapshots. Uses the documented history formula implemented independently of the UEL; source mapping and parser merit independent review. This does not establish path stability.'}
out['derived_model_sha256']=hashlib.sha256((ev/'gp_history_model_1427382.npz').read_bytes()).hexdigest().upper()
(ev/'gp_history_fil_1427382_summary.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8'); print(json.dumps(out,indent=2))
