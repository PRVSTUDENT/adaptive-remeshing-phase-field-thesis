#!/usr/bin/env python3
"""Render separate mesh-only and damage-only images for C2 R12 cycle15 accepted documented snap."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
SNAP=HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_r12/attempts/cycle15_att01_h0_r9/mesh_damage_snapshot.json"
OUT=HERE/"separate_frames_20261223"; TAG="C2_R12_cycle15_att01_h0_r9"
s=json.loads(SNAP.read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in s["nodes"]}; dn={int(r[0]):float(r[1]) for r in s["d_node"]}
polys=[]; dv=[]
for q in s["quads"]:
 ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dv.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
for t in s["tris"]:
 ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dv.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
tip=s.get("tip_xy_mm") or [None,None]; holes=[(0.65,0.65,0.1)]
label="C2 R12 cycle15 ACCEPTED_DOCUMENTED_SNAP (RF2 0.3102266 kN = 56.991% peak; cycle16 failed)"
fig,ax=plt.subplots(figsize=(7.2,7.2),dpi=180); ax.add_collection(PolyCollection(polys,facecolors="white",edgecolors="#1f1f1f",linewidths=0.16,antialiased=True))
for hx,hy,hr in holes: ax.add_patch(Circle((hx,hy),hr,facecolor="white",edgecolor="none",zorder=4))
ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([]); ax.set_title(f"{label} — mesh-only ({len(polys)} elems)",fontsize=9)
fig.tight_layout(); mp=OUT/f"{TAG}_mesh_only.png"; fig.savefig(mp,bbox_inches="tight",facecolor="white"); plt.close(fig)
fig,ax=plt.subplots(figsize=(7.2,7.2),dpi=180); pc=PolyCollection(polys,array=np.asarray(dv,dtype=float),cmap="viridis",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc)
for hx,hy,hr in holes: ax.add_patch(Circle((hx,hy),hr,facecolor="white",edgecolor="none",zorder=4))
if tip[0] is not None: ax.plot(float(tip[0]),float(tip[1]),marker="*",color="#ff2d2d",markersize=13,zorder=6)
ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal"); ax.set_xticks([]); ax.set_yticks([]); ax.set_title(f"{label} — damage-only (no mesh edges)",fontsize=9); fig.colorbar(pc,ax=ax,fraction=0.046,pad=0.03,label="damage d")
fig.tight_layout(); dp=OUT/f"{TAG}_damage_only.png"; fig.savefig(dp,bbox_inches="tight",facecolor="white"); plt.close(fig)
print(json.dumps({"elems":len(polys),"d_max":round(float(max(dv)),4),"mesh_only":str(mp.relative_to(ROOT)).replace("\\","/"),"damage_only":str(dp.relative_to(ROOT)).replace("\\","/")}))
