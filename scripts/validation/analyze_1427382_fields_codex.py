"""Selected ODB overlay-state audit; chronological selection is evaluation only."""
import json
import math
from collections import defaultdict
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
from scripts.validation.analyze_1427313_r3_solve import connected_elem_front_set

ev = Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
s = (ev/'odb_selected_fields_raw.txt').read_text(encoding='utf-8-sig')
blocks = json.loads(s.split('JSON_BEGIN',1)[1].split('JSON_END',1)[0])
m = v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH)
nodes, quads, tris = m['nodes'], m['quads'], m['tris']
elems = dict(quads); elems.update(tris)
donor = v._load_donor_124_raw()
dsets = {frozenset(c) for x in (donor['quads'], donor['tris']) for c in x.values()}
ic = v.p_r3._parse_serialized_incr_u_ic(v.INP_PATH)
core = np.array([nodes[n] for n, value in ic['lb_by_nid'].items() if n in nodes and value >= 0.5])
tree = cKDTree(core)
new = [eid for eid, c in elems.items() if frozenset(c) not in dsets]
centers = np.array([np.mean([nodes[n] for n in elems[e]], axis=0) for e in new])
halo = {e for e, dist in zip(new, tree.query(centers)[0]) if dist <= 3.0}
assert len(halo) == 769, len(halo)
(ev/'halo_reconstructed_1427382.json').write_text(json.dumps({'status':'RECONSTRUCTED_NOT_INDEPENDENTLY_AUTHENTICATED','receiver_element_ids':sorted(halo)},indent=2)+'\n',encoding='utf-8')
offset = 2*len(elems)
states = {}
for key, data in blocks.items():
    by_e = defaultdict(list); by_h = defaultdict(list)
    for label, gp, value in data['SDV1']:
        if label-offset in elems: by_e[label-offset].append(value)
    for label, gp, value in data['SDV2']:
        if label-offset in elems: by_h[label-offset].append(value)
    assert len(by_e) == len(by_h) == len(elems)
    states[key] = {'d': {e:max(x) for e,x in by_e.items()}, 'h': {e:max(x) for e,x in by_h.items()}}
hold = states['Step-1-Hold_1']['d']
summary = {'halo_count':len(halo), 'definition':'new receiver elements with centroid within 3 mm of a serialized lower-bound node >= 0.5', 'states':{}}
previous = None
for key in ['Step-1-Hold_1','Step-2-Advance_11','Step-2-Advance_48','Step-2-Advance_60','Step-2-Advance_183','Step-2-Advance_450']:
    d=states[key]['d']; front=connected_elem_front_set(nodes,quads,tris,d)
    connected=set(front['connected_elements']); activated={e for e in connected & halo if hold[e] < .5}
    ratios=[]
    for e in activated:
        xy=[nodes[n] for n in elems[e]]
        area=abs(sum(xy[i][0]*xy[(i+1)%len(xy)][1]-xy[(i+1)%len(xy)][0]*xy[i][1] for i in range(len(xy))))*.5
        ratios.append(math.sqrt(area)/float(v.L0_MM) if hasattr(v,'L0_MM') else math.sqrt(area)/float(v.pr.PROPS_MAT[0]))
    current={name:{(x[0],x[1]):x[2] for x in blocks[key][name]} for name in ('SDV1','SDV2')}
    changes={}
    if previous is not None:
        for name in ('SDV1','SDV2'):
            assert current[name].keys() == previous[name].keys()
            changes[name+'_min_vs_previous_selected'] = min(current[name][p]-previous[name][p] for p in current[name])
    previous=current
    summary['states'][key]={'connected_tip_x_mm':front['tip_x_mm'],'connected_elements':len(connected), 'new_connected_halo_activations':len(activated), 'activated_receiver_element_ids':sorted(activated), 'new_halo_h_l0_min':min(ratios) if ratios else None,'new_halo_h_l0_median':float(np.median(ratios)) if ratios else None,'new_halo_h_l0_max':max(ratios) if ratios else None,'new_halo_h_l0_above_0_5_count':sum(x>0.5 for x in ratios),'min_element_max_damage_change_vs_hold':min(d[e]-hold[e] for e in elems), 'overlay_pointwise_sampled_changes':changes}
(ev/'selected_fields_1427382_codex_summary_r1.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
fig, axs=plt.subplots(2,2,figsize=(12,7), constrained_layout=True)
for ax,key in zip(axs.flat,['Step-1-Hold_1','Step-2-Advance_48','Step-2-Advance_183','Step-2-Advance_450']):
    ids=list(elems); polys=[[nodes[n] for n in elems[e]] for e in ids]
    coll=PolyCollection(polys,array=np.array([states[key]['d'][e] for e in ids]),cmap='inferno',clim=(0,1),edgecolors='none')
    ax.add_collection(coll); ax.set_xlim(8,22); ax.set_ylim(66,74); ax.set_aspect('equal'); ax.set_title(key.replace('_',' ')); ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)')
fig.colorbar(coll,ax=axs,label='overlay SDV1: element corner mean')
out=Path('results/figures/method_c_case3_n3_res/fig_1427382_selected_damage_codex.png'); fig.savefig(out,dpi=180); plt.close(fig)
print(json.dumps(summary,indent=2))
