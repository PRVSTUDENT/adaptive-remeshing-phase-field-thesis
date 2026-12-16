"""Render authentic C06 input mesh and terminal nodal damage; no solver execution."""
from pathlib import Path
import hashlib, json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
from matplotlib.collections import LineCollection
root=Path(r'D:\Master thesis\Adaptive remeshing')
deck=root/'models/pandey_kumar_mode1/325_c22_restart_investigation/prospective_prep/PK_METHOD_C_CASE3_CYCLE6.inp'
state=Path(__file__).resolve().parent/'case3_c06_terminal_nodal.json'
expected_deck='cd943a434a604474cf7531da0bb81503d4e2c04ca442c059153a2d8f7dbfb2c0'
expected_state='f89a7fa1dfc25f9387017617fcd6edd02495e08b086044d26f9a499a3ff67fbe'
assert hashlib.sha256(deck.read_bytes()).hexdigest()==expected_deck
assert hashlib.sha256(state.read_bytes()).hexdigest()=='12d9501fb271ec0614c4a79d9c6f0b0a61bc357f062f7f79e8e2b79e5feb6a99'
s=json.loads(state.read_bytes()); assert s['source_sha256']==expected_state; assert s['num_nodes']==15085  # includes the reference point
nodes={}; cells=[]; section=None
for line in deck.read_text(encoding='ascii',errors='replace').splitlines():
 line=line.strip()
 if not line or line.startswith('**'):continue
 if line.startswith('*'):
  low=line.upper();section='node' if low=='*NODE' else ('element' if low.startswith('*ELEMENT, TYPE=U1,') or low.startswith('*ELEMENT, TYPE=U3,') else None);continue
 if section is None:continue
 parts=[x.strip() for x in line.split(',') if x.strip()]
 if section=='node' and len(parts)>=3:
  try: idx=int(parts[0]);nodes[idx]=(float(parts[1]),float(parts[2]))
  except ValueError: pass
 elif section=='element' and len(parts)>=4:
  try: cells.append([int(x) for x in parts[1:]])
  except ValueError: pass
assert len(cells)==15034
ids=sorted(set(n for c in cells for n in c)); assert len(ids)==15084 and all(str(i) in s['d_nodal'] for i in ids)
xy=np.array([nodes[i] for i in ids]); index={n:i for i,n in enumerate(ids)}; damage=np.array([s['d_nodal'][str(i)] for i in ids]); assert damage.min()>=-1e-8 and damage.max()<=1+1e-8
tri=[];edges=[]
for c in cells:
 v=[index[n] for n in c]
 if len(v)==3:tri.append(v)
 elif len(v)==4:tri.extend([[v[0],v[1],v[2]],[v[0],v[2],v[3]]])
 else: raise ValueError('unexpected element connectivity')
 edges.extend([(xy[v[i]],xy[v[(i+1)%len(v)]]) for i in range(len(v))])
plt.rcParams.update({'font.family':'serif','font.size':10,'axes.labelsize':11,'xtick.labelsize':9,'ytick.labelsize':9})
out=Path(__file__).resolve().parent
fig,ax=plt.subplots(figsize=(6,7));ax.add_collection(LineCollection(edges,linewidths=.12,colors='#405970',rasterized=True));ax.autoscale();ax.set_aspect('equal');ax.set_xlabel('x (mm)');ax.set_ylabel('y (mm)');ax.set_title('C06 receiver mesh: 15,034 physical elements');fig.tight_layout();fig.savefig(out/'fig_ch4_c06_mesh.png',dpi=220);plt.close(fig)
fig,ax=plt.subplots(figsize=(6,7));m=ax.tripcolor(mtri.Triangulation(xy[:,0],xy[:,1],triangles=np.array(tri)),damage,shading='gouraud',cmap='viridis',vmin=0,vmax=1,rasterized=True);ax.set_aspect('equal');ax.set_xlabel('x (mm)');ax.set_ylabel('y (mm)');ax.set_title('C06 terminal nodal damage, $u_2=0.11001$ mm');fig.colorbar(m,ax=ax,label='Nodal damage $d$',shrink=.8);fig.tight_layout();fig.savefig(out/'fig_ch4_c06_nodal_damage.png',dpi=220);plt.close(fig)
print('nodes',len(ids),'cells',len(cells),'nodal range',damage.min(),damage.max())
