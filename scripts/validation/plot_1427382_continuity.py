"""Plot the authenticated Hold and the two accepted offline substeps."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v
ev=Path('results/validation/evidence_stage_n3_1427382_n3_early_r1_solve')
raw=(ev/'hold_committed_snapshot_raw.txt').read_text(encoding='utf-8-sig')
snap=json.loads(raw.split('JSON_BEGIN')[1].split('JSON_END')[0])
fields=[{int(n):float(x[1]) for n,x in snap['nodes'].items()}]
for i in (1,2):
    z=np.load(ev/('continuity_1427382_step_%02d.npz'%i))
    fields.append({int(n):float(d) for n,d in zip(z['all_nids'],z['d'])})
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH); elems=dict(m['quads']); elems.update(m['tris']); ids=list(elems)
polys=[[m['nodes'][n] for n in elems[e]] for e in ids]
labels=['Hold U2=0.04513614 mm','Step 1 U2=0.04523614 mm','Step 2 U2=0.04533614 mm']
dest=Path('results/figures/method_c_case3_n3_res')
def draw(ax,label,field):
    vals=np.array([sum(field[n] for n in elems[e])/len(elems[e]) for e in ids])
    col=PolyCollection(polys,array=vals,cmap='inferno',clim=(0,1),edgecolors='none'); ax.add_collection(col)
    ax.set(xlim=(11,17),ylim=(68,72),xlabel='x (mm)',ylabel='y (mm)',title=label); ax.set_aspect('equal'); return col
fig,axes=plt.subplots(1,3,figsize=(15,4),constrained_layout=True)
for ax,label,field in zip(axes,labels,fields): col=draw(ax,label,field)
fig.colorbar(col,ax=axes,label='Mean corner damage'); fig.suptitle('Offline substeps 1–2; substep 3 did not converge within budget')
fig.savefig(dest/'fig_1427382_continuity_comparison.png',dpi=180); plt.close(fig)
for i,(label,field) in enumerate(zip(labels,fields)):
    fig,ax=plt.subplots(figsize=(8,6),constrained_layout=True); col=draw(ax,label,field); fig.colorbar(col,ax=ax,label='Mean corner damage')
    fig.savefig(dest/('fig_1427382_continuity_state_%02d.png'%i),dpi=220); plt.close(fig)
