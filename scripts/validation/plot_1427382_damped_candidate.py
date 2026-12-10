"""Visualize authenticated Hold and one offline displacement candidate."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
s=(ev/'hold_committed_snapshot_raw.txt').read_text(encoding='utf-8-sig'); snap=json.loads(s.split('JSON_BEGIN')[1].split('JSON_END')[0])
hold={int(n):float(x[1]) for n,x in snap['nodes'].items()}; z=np.load(ev/'damped_monolithic_1427382_candidate.npz'); candidate={int(n):float(d) for n,d in zip(z['all_nids'],z['d'])}
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH); elems=dict(m['quads']); elems.update(m['tris']); ids=list(elems)
polys=[[m['nodes'][n] for n in elems[e]] for e in ids]
fig,axes=plt.subplots(1,2,figsize=(11,4),constrained_layout=True)
for ax,label,field in [(axes[0],'Live Hold: U2 = 0.04513614 mm',hold),(axes[1],'Offline candidate: U2 = 0.04563614 mm',candidate)]:
    values=np.array([sum(field[n] for n in elems[e])/len(elems[e]) for e in ids])
    col=PolyCollection(polys,array=values,cmap='inferno',clim=(0,1),edgecolors='none'); ax.add_collection(col)
    ax.set(xlim=(11,17),ylim=(68,72),xlabel='x (mm)',ylabel='y (mm)',title=label); ax.set_aspect('equal')
fig.colorbar(col,ax=axes,label='Mean corner damage'); fig.suptitle('One offline equilibrium; continuity and stability not established')
fig.savefig('results/figures/method_c_case3_n3_res/fig_1427382_damped_candidate.png',dpi=180)
