import json
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; SRC=HERE/"latest_progress_20261229_1654"; OUT=HERE/"latest_progress_images_20261229_1654"; OUT.mkdir(parents=True,exist_ok=True)
CASES=[
 ("c2_r10_1431900","C2_R10","Case 2 R10 1431900 — accepted cycle 6 (current c7 att10 h2 enlarge7)","u2 0.0075651429 mm · RF2 0.47922433 kN = 92.04% peak 0.52064362 kN · NOT severed · 26,828 elems · secondary right comp 45 nodes maxx .773 maxd .9702; no right-edge exit",(0,1,0,1)),
 ("fresh_c2_pb_1431902","C2_PB_1431902","Fresh Case 2 PB 1431902 — accepted cycle 7 (current c8 att11 h10 cap)","u2 0.0078651429 mm · RF2 0.32676534 kN = 62.78% peak 0.52045853 kN · NOT severed · 25,985 elems · main 437 nodes; right comp 361 nodes maxx .866 maxd 1.0; tiny corner comp; no right-edge exit",(0,1,0,1)),
 ("fresh_c3_pbc_1431925","C3_PBC_1431925","Fresh Case 3 PBC 1431925 — accepted cycle 4 (current c5 att5 h0 enlarge4)","u2 0.086628874 mm · RF2 4.0984402 kN = 84.95% peak 4.8243558 kN · NOT severed · 55,903 elems · single primary comp 1,896 nodes tip (20.16,69.01); no right-edge exit",(0,65,0,120)),
]
for tag,prefix,title,sub,lim in CASES:
 d=SRC/tag; snap=json.loads((d/"mesh_damage_snapshot.json").read_text()); cp=json.loads((d/"checkpoint.json").read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; polys=[]; dvals=[]; edges=set()
 for q in snap["quads"]:
  ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for k in range(4): a,b=ids[k],ids[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
 for t in snap["tris"]:
  ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for k in range(3): a,b=ids[k],ids[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
 dvals=np.asarray(dvals,float)
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(15.5,10.2),dpi=120,facecolor="white"); canvas=FigureCanvasAgg(fig)
  fig.text(0.5,0.955,title,ha="center",va="center",fontsize=18,fontweight="bold")
  fig.text(0.5,0.922,sub,ha="center",va="center",fontsize=11,color="#333333")
  ax=fig.add_axes([0.26,0.09,0.48,0.72]); ax.set_xlim(lim[0],lim[1]); ax.set_ylim(lim[2],lim[3]); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.09,antialiased=False)); ax.set_title("Latest accepted mesh — mesh only",fontsize=16,pad=10); outp=OUT/f"{prefix}_accepted_c{cp['accepted_cycles']}_mesh_only.png"
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Latest accepted phase-field damage — damage only",fontsize=16,pad=10); cax=fig.add_axes([0.77,0.09,0.015,0.72]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/f"{prefix}_accepted_c{cp['accepted_cycles']}_damage_only.png"
  canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); print(outp.relative_to(ROOT).as_posix(),outp.stat().st_size)
