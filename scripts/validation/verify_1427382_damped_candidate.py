"""Independent readback and damage/front/history audit for the offline candidate."""
import json
from pathlib import Path
import numpy as np
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation import generate_1427139_forensics_and_figure as gf
from scripts.validation import analyze_1427313_r3_solve as front
ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
s=(ev/'hold_committed_snapshot_raw.txt').read_text(encoding='utf-8-sig'); snap=json.loads(s.split('JSON_BEGIN')[1].split('JSON_END')[0])
z=np.load(ev/'damped_monolithic_1427382_candidate.npz'); m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
mod=v.pr.build_sparse_model(m['nodes'],m['quads'],m['tris'],m['nsets'],v.pr.PROPS_MAT)
nids=[int(n) for n in z['all_nids']]; assert nids==mod['all_nids']
ix=mod['nid_to_idx']; hold={int(n):float(vv[1]) for n,vv in snap['nodes'].items()}; actual={int(n):float(z['d'][ix[int(n)]]) for n in hold}
delta={n:actual[n]-hold[n] for n in hold}; worst=max(delta,key=delta.get)
def means(d): return {e:sum(d[n] for n in c)/len(c) for x in (m['quads'],m['tris']) for e,c in x.items()}
a=front.connected_elem_front_set(m['nodes'],m['quads'],m['tris'],means(hold)); b=front.connected_elem_front_set(m['nodes'],m['quads'],m['tris'],means(actual))
prev={(int(x[0]),int(x[1])):float(x[3]) for x in snap['gps']}; current={(int(e),int(g)):float(h) for e,g,h in zip(z['gp_eids'],z['gp_kpts'],z['h'])}
hq=np.array([[prev[(int(e),g)] for g in range(1,5)] for e in mod['q_eids']]); ht=np.array([prev[(int(e),1)] for e in mod['t_eids']]); q,t=gf._update_h_trial(mod,z['u'],hq,ht)
err=[]
for i,e in enumerate(mod['q_eids']):
    for g in range(1,5): err.append(abs(current[(int(e),g)]-float(q[i,g-1])))
for i,e in enumerate(mod['t_eids']): err.append(abs(current[(int(e),1)]-float(t[i])))
ds=np.array(list(delta.values())); out={'nodes':len(hold),'gp_count':len(current),'min_damage_change':float(ds.min()),'max_damage_change':float(ds.max()),'max_damage_change_node':worst,'max_damage_change_xy_mm':list(m['nodes'][worst]),'count_damage_growth_gt_0p01':int(np.sum(ds>0.01)),'count_damage_growth_gt_0p1':int(np.sum(ds>0.1)),'hold_connected_tip_x_mm':a['tip_x_mm'],'candidate_connected_tip_x_mm':b['tip_x_mm'],'hold_connected_count':a['connected_elem_count'],'candidate_connected_count':b['connected_elem_count'],'max_abs_gp_history_law_readback_error':max(err),'qualification':'Readback verifies the documented update implementation against the same formula; it is not an independent constitutive implementation and a single end state does not establish a continuous stable path.'}
(ev/'damped_monolithic_1427382_readback.json').write_text(json.dumps(out,indent=2)+'\n',encoding='utf-8'); print(json.dumps(out,indent=2))
