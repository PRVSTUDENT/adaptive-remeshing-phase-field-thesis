"""Visualize authenticated 1427568 committed states; failed increment excluded."""
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
import numpy as np
from scripts.validation import verify_n3_early_r1_preflight_qa15_to_qa17 as v

ev=Path('results/validation/evidence_stage_n3_1427568_dc_ext_r1_solve')
prev=Path('results/validation/evidence_stage_n3_1427503_dc_qual_solve/production_1427503_states_compact.npz')
z=np.load(prev); end=np.load(ev/'dc_ext_r1_step3_terminal_state.npz'); a=json.loads((ev/'production_1427568_scientific_audit.json').read_text())
assert np.array_equal(z['all_nids'],end['all_nids'])
m=v.sl.parse_case3_mesh_and_sets_from_inp(v.INP_PATH); elems=dict(m['quads']); elems.update(m['tris']); ids=list(elems)
polys=[[m['nodes'][n] for n in elems[e]] for e in ids]
def means(d):
    field={int(n):float(x) for n,x in zip(z['all_nids'],d)}
    return np.array([sum(field[n] for n in elems[e])/len(elems[e]) for e in ids])
fields=[means(z['d_hold']),means(z['d_term']),means(end['d'])]
labels=['Hold U2=0.045136 mm','Step 2 inc 11 U2=0.045636 mm','Step 3 inc 15 U2=0.046251 mm']
out=Path('results/figures/method_c_case3_n3_res'); out.mkdir(parents=True,exist_ok=True)
def draw(ax,field,label):
    col=PolyCollection(polys,array=field,cmap='inferno',clim=(0,1),edgecolors='none'); ax.add_collection(col)
    ax.set(xlim=(11,17),ylim=(68,72),xlabel='x (mm)',ylabel='y (mm)',title=label); ax.set_aspect('equal'); return col
fig,axes=plt.subplots(1,3,figsize=(15,4),constrained_layout=True)
for ax,f,label in zip(axes,fields,labels): col=draw(ax,f,label)
fig.colorbar(col,ax=axes,label='Element mean damage'); fig.suptitle('Job 1427568: committed states; Step 3 terminated before target')
fig.savefig(out/'fig_1427568_damage_comparison.png',dpi=180); plt.close(fig)
for i,(f,label) in enumerate(zip(fields,labels)):
    fig,ax=plt.subplots(figsize=(8,6),constrained_layout=True); col=draw(ax,f,label); fig.colorbar(col,ax=ax,label='Element mean damage'); fig.savefig(out/('fig_1427568_state_%02d.png'%i),dpi=220); plt.close(fig)
fig,axes=plt.subplots(1,2,figsize=(10,4),constrained_layout=True)
for st in (1,2,3):
    rows=[r for r in a['increments'] if r['step']==st]
    axes[0].plot([r['u2_total_mm'] for r in rows],[r['rf2_recon_kN'] for r in rows],'.-',label='Step %d'%st)
    axes[1].plot([r['u2_total_mm'] for r in rows],[r['tip_x_mm'] for r in rows],'.-',label='Step %d'%st)
axes[0].set(xlabel='U2 (mm)',ylabel='Reconstructed RF2 (kN)'); axes[1].set(xlabel='U2 (mm)',ylabel='Connected front x (mm)')
for ax in axes: ax.legend(); ax.grid(alpha=.3)
fig.suptitle('Committed states only; no trigger detected before solver failure')
fig.savefig(out/'fig_1427568_force_front.png',dpi=180); plt.close(fig)
