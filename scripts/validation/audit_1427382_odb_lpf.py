"""Join actual ODB LPF history to ODB frames and RP increment data."""
import json
from pathlib import Path
ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
def load(name):
    t=(ev/name).read_text(encoding='utf-8-sig'); return json.loads(t.split('JSON_BEGIN',1)[1].split('JSON_END',1)[0])
h=load('odb_history_channels_raw.txt'); f=load('odb_reference_point_extraction_raw.txt')
hist=h['Step-2-Advance']['Assembly Assembly-1']['LPF']; frames=f['steps']['Step-2-Advance']
assert len(hist)==len(frames)==451
rows=[]
for (time,lpf),frame in zip(hist,frames):
    assert abs(time-frame['frame_value'])<1e-6
    rows.append({'inc':frame['increment'],'frame_value':frame['frame_value'],'actual_odb_lpf':lpf,'odb_increment_u2_mm':frame['U'][1],'difference_u2_minus_0p03_lpf_mm':frame['U'][1]-.03*lpf})
out={'source':'ODB Assembly Assembly-1 LPF history output; joined to frameValue only as time index, not equated to LPF','rows':rows,'max_abs_u2_minus_0p03_lpf_mm':max(abs(r['difference_u2_minus_0p03_lpf_mm']) for r in rows),'history_channels':{k:{r:list(v) for r,v in x.items()} for k,x in h.items()},'qualification':'No ODB ALLWK or internal-energy history output exists; RP trapezoidal work is independently derived.'}
(ev/'odb_lpf_1427382_audit.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8')
print('LPF rows',len(rows),'max U2 disagreement',out['max_abs_u2_minus_0p03_lpf_mm'],'inc48',rows[48],'inc450',rows[450])
