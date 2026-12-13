# -*- coding: utf-8 -*-
"""Evidence consolidation figures (existing states only, 0 solves/assemblies).
Outputs: donor/receiver/V3 damage maps side-by-side; residual trajectories
(F04/F06) diagnostic plot. Authentic NPZ arrays only.
"""
from __future__ import division, print_function
import json, os, sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
def load_mesh_json(p):
    m=json.load(open(p)); nodes={int(k):tuple(v) for k,v in m["nodes"].items()}
    quads={int(k):list(v) for k,v in m["quads"].items()}; tris={int(k):list(v) for k,v in m["tris"].items()}
    return nodes,quads,tris
def plot_damage(nodes,quads,tris,nids,d,title,ax):
    idx={int(n):i for i,n in enumerate(nids)}
    xs=np.array([nodes[int(n)][0] for n in nids]); ys=np.array([nodes[int(n)][1] for n in nids])
    tris_idx=[]
    for conn in list(quads.values()):
        idxs=[idx[int(n)] for n in conn if int(n) in idx]
        if len(idxs)==4: tris_idx.append([idxs[0],idxs[1],idxs[2]]); tris_idx.append([idxs[0],idxs[2],idxs[3]])
    for conn in tris.values():
        idxs=[idx[int(n)] for n in conn if int(n) in idx]
        if len(idxs)==3: tris_idx.append(idxs)
    tri=mtri.Triangulation(xs,ys,np.array(tris_idx))
    tc=ax.tripcolor(tri,d,cmap="viridis",vmin=0,vmax=1,shading="flat")
    ax.set_title(title,fontsize=9); ax.set_aspect("equal"); ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm]")
    return tc
zt=np.load(os.path.join(REPO,"results/validation/case3_t2_v2_terminal_state.npz"))
zr=np.load(os.path.join(REPO,"results/validation/case3_t2_f1852_receiver_state.npz"))
zv=np.load(os.path.join(REPO,"results/validation/case3_f1852_forward_v3_state.npz"))
mesh=json.load(open(os.path.join(REPO,"results/validation/case3_t2_f1852_receiver_mesh.json")))
rn={int(k):tuple(v) for k,v in mesh["nodes"].items()}; rq={int(k):list(v) for k,v in mesh["quads"].items()}; rt={int(k):list(v) for k,v in mesh["tris"].items()}
# donor mesh from deck NPZ arrays: use receiver mesh for receiver/V3; donor via state arrays + deck parse
PKG=os.path.join(REPO,"models","pandey_kumar_mode1","312_method_c_case3_n2_n3_hpc","src")
sys.path.insert(0,PKG)
import state_transfer_and_deck as std
mr=std.sl.parse_case3_mesh_and_sets_from_inp(os.path.join(REPO,"models/pandey_kumar_mode1/290_method_c_case3/PK_METHOD_C_CASE3_CYCLE1_REFINED_JOB2.inp"))
fig,axes=plt.subplots(1,3,figsize=(15,5))
tc=plot_damage(mr["nodes"],mr["quads"],mr["tris"],[int(x) for x in zt["all_nids"]],zt["d"],"T2 donor @0.05 (RF2 3.900880)",axes[0])
plot_damage(rn,rq,rt,[int(x) for x in zr["all_nids"]],zr["d"],"Receiver re-equilibrated @0.05 (RF2 3.887928, -0.33%)",axes[1])
plot_damage(rn,rq,rt,[int(x) for x in zv["all_nids"]],zv["d"],"V3 forward @0.05025 (RF2 3.904847)",axes[2])
fig.colorbar(tc,ax=axes,label="damage d")
fig.suptitle("Case3 Method C chain: T2 -> F1852 transition #1 -> V3 forward (authentic states)")
out=os.path.join(REPO,"results/figures/case3_methodc_chain_damage.png")
os.makedirs(os.path.dirname(out),exist_ok=True); fig.savefig(out,dpi=150); plt.close(fig)
print("saved",out)
# residual trajectories F04 + F06
for name,rel in [("F04","results/validation/case3_f1852_factorial_f04.json"),("F06","results/validation/case3_f1852_factorial_f06.json"),("F02","results/validation/case3_f1852_factorial_f02.json")]:
    d=json.load(open(os.path.join(REPO,rel)))
    h=[r for r in d.get("history",[]) if r.get("phase_stationarity_inf") is not None]
    if h:
        xs=[r.get("sweep",r.get("iter",0)) for r in h]; ys=[r["phase_stationarity_inf"] for r in h]
        plt.plot(xs,ys,".-",ms=2,label=name)
plt.axhline(1e-6,color="r",ls="--",label="gate 1e-6"); plt.yscale("log"); plt.xlabel("iteration"); plt.ylabel("phase stationarity [inf]")
plt.title("Factorial phase trajectories (diagnostic, nonconverged)"); plt.legend()
out2=os.path.join(REPO,"results/figures/case3_factorial_residuals.png"); plt.savefig(out2,dpi=150); plt.close()
print("saved",out2)
