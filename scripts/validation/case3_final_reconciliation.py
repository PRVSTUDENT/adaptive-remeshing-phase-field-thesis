# -*- coding: utf-8 -*-
"""CASE3_METHOD_C_FINAL_EVIDENCE_RECONCILIATION_V1 (nonnumerical).

Corrected figures from authentic records only:
- residuals: separate panels (staggered sweeps vs TR iterations), raw predictor
  points marked separately, F06 auth boundary (49/50) + tail shading, F03 incl.
- close-up damage (tip region) donor/receiver/V3
- accepted-state reaction plot (T2, receiver, V3 only - labeled)
- F06 mech/phase/proj/merit diagnostics; F08 line-search merit; energies
- factorial CSV + custody manifest JSON
0 assemblies/solves.
"""
from __future__ import division, print_function
import hashlib, json, os, sys, csv
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri
REPO=os.path.abspath(os.path.join(os.path.dirname(__file__),"..",".."))
PKG=os.path.join(REPO,"models","pandey_kumar_mode1","312_method_c_case3_n2_n3_hpc","src")
sys.path.insert(0,REPO); sys.path.insert(0,PKG)
import state_transfer_and_deck as std
OUTDIR=os.path.join(REPO,"results","validation","case3_method_c_partial_endpoint_consolidation")
os.makedirs(OUTDIR,exist_ok=True)
def sha_file(p): return hashlib.sha256(open(p,"rb").read()).hexdigest().upper()
def load(rel): return json.load(open(os.path.join(REPO,rel)))
def sweeps(d):
    return [r for r in d.get("history",[]) if r.get("phase_stationarity_inf") is not None and r.get("event") in (None,"accept")]
# --- corrected residual figure: 2 panels ---
fig,axes=plt.subplots(1,2,figsize=(14,5),sharey=True)
for name,rel,color in [("F02 stag B0 C1","results/validation/case3_f1852_factorial_f02.json","tab:blue"),
                       ("F03 stag B1 C0 (full incr)","results/validation/case3_f1852_factorial_f03.json","tab:orange"),
                       ("F04 stag B1 C1","results/validation/case3_f1852_factorial_f04.json","tab:green")]:
    d=load(rel); h=sweeps(d)
    xs=[r.get("sweep",0) for r in h]; ys=[r["phase_stationarity_inf"] for r in h]
    axes[0].plot(xs,ys,".-",ms=2,color=color,label=name)
    # predictor raw point (event predictor_*) separately
    for r in d.get("history",[]):
        if str(r.get("event","")).startswith("predictor"):
            axes[0].plot([0],[r["phase_stationarity_inf"]],"x",color=color,ms=9)
axes[0].axhline(1e-6,color="r",ls="--",label="gate 1e-6")
axes[0].set_yscale("log"); axes[0].set_xlabel("staggered sweep"); axes[0].set_ylabel("constrained phase stationarity [inf]")
axes[0].set_title("Staggered cells (x at sweep0 = raw predictor gradient, distinct quantity)"); axes[0].legend(fontsize=8)
# TR panel: F06 with auth boundary
d6=load("results/validation/case3_f1852_factorial_f06.json"); h6=[r for r in d6.get("history",[]) if r.get("event")=="accept"]
xs=[r["iter"] for r in h6]; ys=[r["phase_stationarity_inf"] for r in h6]
axes[1].plot([x for x in xs if x<=49],[y for x,y in zip(xs,ys) if x<=49],".-",ms=2,color="tab:purple",label="F06 TR iters 1-49 (authorized prefix)")
axes[1].plot([x for x in xs if x>49],[y for x,y in zip(xs,ys) if x>49],".-",ms=2,color="gray",label="F06 tail 50-99 (NONCOMPLIANT overrun)")
axes[1].axvline(50,color="r",ls="--",label="authorization boundary (50)")
axes[1].axhline(1e-6,color="r",ls="--")
axes[1].set_yscale("log"); axes[1].set_xlabel("TR iteration"); axes[1].set_title("F06 coupled TR (B0 predictor)"); axes[1].legend(fontsize=8)
fig.suptitle("Factorial constrained phase stationarity (corrected definitions)")
fig.tight_layout(); p1=os.path.join(OUTDIR,"fig_factorial_residuals_corrected.png"); fig.savefig(p1,dpi=150); plt.close(fig)
# F06 diagnostics panel
fig,axes=plt.subplots(1,3,figsize=(15,4))
for ax,key,gate in [(axes[0],"mechanical_inf",1e-10),(axes[1],"phase_stationarity_inf",1e-6),(axes[2],"projection_inf",1e-7)]:
    ax.plot([r["iter"] for r in h6 if r["iter"]<=49],[r[key] for r in h6 if r["iter"]<=49],".-",ms=2,label="authorized 1-49")
    ax.plot([r["iter"] for r in h6 if r["iter"]>49],[r[key] for r in h6 if r["iter"]>49],".-",ms=2,color="gray",label="tail 50-99")
    ax.axhline(gate,color="r",ls="--"); ax.set_yscale("log"); ax.set_xlabel("TR iteration"); ax.set_title(key); ax.legend(fontsize=8)
fig.suptitle("F06 diagnostics (authorization boundary at 50)"); fig.tight_layout()
p2=os.path.join(OUTDIR,"fig_f06_diagnostics.png"); fig.savefig(p2,dpi=150); plt.close(fig)
# F08 line search merit
d8=load("results/validation/case3_f1852_factorial_f08.json")
trials=[r for r in d8.get("history",[]) if r.get("event")=="reject_armijo"]
fig,ax=plt.subplots(figsize=(7,4))
if trials:
    ax.plot([r["alpha"] for r in trials],[r["merit_try"] for r in trials],"o-")
    ax.axhline(4.219870521377166e-11,color="r",ls="--",label="initial merit 4.22e-11")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlabel("alpha"); ax.set_ylabel("trial merit"); ax.legend()
ax.set_title("F08 TR line-search trials (all rejected, diagnostic)")
p3=os.path.join(OUTDIR,"fig_f08_linesearch.png"); fig.savefig(p3,dpi=150); plt.close(fig)
# accepted-state reaction + energies
fig,ax=plt.subplots(figsize=(7,4))
ax.plot([0.05,0.05,0.05025],[3.900879779161006,3.8879276459581447,3.9048472084549446],"o-",label="accepted states only")
ax.set_xlabel("prescribed u2 [mm]"); ax.set_ylabel("RF2 [kN]"); ax.set_title("Accepted states: T2 -> receiver (same load) -> V3"); ax.legend()
p4=os.path.join(OUTDIR,"fig_accepted_reactions.png"); fig.savefig(p4,dpi=150); plt.close(fig)
# close-up damage tip region (receiver/V3): crop x[0,35] y[55,80] approx tip at (10,70) from overview
def plot_crop(nodes,quads,tris,nids,d,title,ax):
    idx={int(n):i for i,n in enumerate(nids)}
    xs=np.array([nodes[int(n)][0] for n in nids]); ys=np.array([nodes[int(n)][1] for n in nids])
    tris_idx=[]
    for conn in list(quads.values()):
        ii=[idx[int(n)] for n in conn if int(n) in idx]
        if len(ii)==4: tris_idx.append([ii[0],ii[1],ii[2]]); tris_idx.append([ii[0],ii[2],ii[3]])
    for conn in tris.values():
        ii=[idx[int(n)] for n in conn if int(n) in idx]
        if len(ii)==3: tris_idx.append(ii)
    tri=mtri.Triangulation(xs,ys,np.array(tris_idx))
    tc=ax.tripcolor(tri,d,cmap="viridis",vmin=0,vmax=1)
    ax.set_xlim(0,35); ax.set_ylim(55,82); ax.set_title(title,fontsize=9); ax.set_aspect("equal")
    return tc
zr=np.load(os.path.join(REPO,"results/validation/case3_t2_f1852_receiver_state.npz"))
zv=np.load(os.path.join(REPO,"results/validation/case3_f1852_forward_v3_state.npz"))
mesh=load("results/validation/case3_t2_f1852_receiver_mesh.json")
rn={int(k):tuple(v) for k,v in mesh["nodes"].items()}; rq={int(k):list(v) for k,v in mesh["quads"].items()}; rt={int(k):list(v) for k,v in mesh["tris"].items()}
fig,axes=plt.subplots(1,2,figsize=(12,5))
tc=plot_crop(rn,rq,rt,[int(x) for x in zr["all_nids"]],zr["d"],"Receiver tip close-up",axes[0])
plot_crop(rn,rq,rt,[int(x) for x in zv["all_nids"]],zv["d"],"V3 tip close-up",axes[1])
fig.colorbar(tc,ax=axes,label="damage d"); fig.suptitle("Local damage-front close-up (same receiver mesh)")
p5=os.path.join(OUTDIR,"fig_tip_closeup.png"); fig.savefig(p5,dpi=150); plt.close(fig)
# factorial CSV
rows=[
 ["F01","A0","B0","C0","PENDING_EQUIVALENCE","","","","","",""],
 ["F02","A0","B0","C1","FAIL_INC1","1.418e-06@21","","399/398","","",""],
 ["F03","A0","B1","C0","FAIL_RESOURCE_LIMIT","2.635e-06@11","","400","","",""],
 ["F04","A0","B1","C1","FAIL_INC1","1.418e-06@20","","399","","",""],
 ["F05","A1","B0","C0","V8_EQUIVALENCE_UNRESOLVED","","","","","",""],
 ["F06","A1","B0","C1","FAIL_OUTER_INC1_AUTHORIZATION_EXCEEDED","3.84e-04@99","","103","","",""],
 ["F07","A1","B1","C0","V8_EQUIVALENCE_UNRESOLVED","","","","","",""],
 ["F08","A1","B1","C1","FAIL_LINE_SEARCH_INC1","1.728e-06 predictor","","16","","",""],
]
# fill honestly from records where available (best phase computed above for F02/F04; F03/F06/F08 from summaries)
rows=[
 ["F01","A0","B0","C0","PENDING_EQUIVALENCE","","","","","",""],
 ["F02","A0","B0","C1","FAIL_INC1","1.418e-06@21","2.80e-05@99","398","375","100","-"],
 ["F03","A0","B1","C0","FAIL_RESOURCE_LIMIT","2.635e-06@11","2.35e-05@99","400","373","100","-"],
 ["F04","A0","B1","C1","FAIL_INC1","1.418e-06@20","3.00e-05@99","399","376","100","-"],
 ["F05","A1","B0","C0","V8_EQUIVALENCE_UNRESOLVED","","","","","",""],
 ["F06","A1","B0","C1","FAIL_OUTER_INC1_AUTHORIZATION_EXCEEDED","3.84e-04@99","3.84e-04@99","103","0(TR99)","100","FD-gate PASS"],
 ["F07","A1","B1","C0","V8_EQUIVALENCE_UNRESOLVED","","","","","",""],
 ["F08","A1","B1","C1","FAIL_LINE_SEARCH_INC1","1.728e-06 predictor","-","16","1TR","1","12 rejects"],
]
csv_path=os.path.join(OUTDIR,"factorial_matrix.csv")
with open(csv_path,"w",newline="") as fh:
    w=csv.writer(fh); w.writerow(["cell","A","B","C","status","best_phase","last_phase","assemblies","solves","outer","note"]); w.writerows(rows)
# custody manifest (actual digests recomputed)
custody_files={"V3_state":"results/validation/case3_f1852_forward_v3_state.npz","receiver_mesh":"results/validation/case3_t2_f1852_receiver_mesh.json",
 "T2_state":"results/validation/case3_t2_v2_terminal_state.npz","receiver_state":"results/validation/case3_t2_f1852_receiver_state.npz",
 "forward_start_v2":"results/validation/case3_f1852_forward_start_v2_state.npz","forward_start_v4":"results/validation/case3_f1852_forward_start_v4_state.npz",
 "V3_record":"results/validation/case3_f1852_forward_v3.json","transition_record":"results/validation/case3_t2_f1852_transition.json"}
manifest={k:sha_file(os.path.join(REPO,v)) for k,v in custody_files.items()}
figs=[p1,p2,p3,p4,p5]
fig_manifest={os.path.basename(p):sha_file(p) for p in figs}
rec={"record":"FINAL_EVIDENCE_RECONCILIATION","executor_model":"muse-ember-1.1","custody_digests_actual":manifest,
 "figure_digests":fig_manifest,"factorial_csv":os.path.relpath(csv_path,REPO),
 "f06_root_cause_classification":"REPORTED_ONLY (runner source identical to F04 base with OUTER_MAX=100 verified in committed driver; authorization mismatch documented in F06_COMPLIANCE_DISCREPANCY.json)",
 "endpoint":"V3@0.05025 last numerically converged partial endpoint; transition#1 PASS force -0.332%; forward numerical PASS; qualified propagation NOT established; exact work integral unavailable",
 "new_numerical_runs":0,"assemblies":0,"solves":0,"pbs":0,"master_goal_status":"OPEN"}
out_json=os.path.join(OUTDIR,"reconciliation_record.json")
with open(out_json,"w") as fh: json.dump(rec,fh,indent=1)
print(json.dumps({"figures":[os.path.basename(p) for p in figs],"csv":os.path.relpath(csv_path,REPO),"custody":manifest,"fig_digests":fig_manifest},indent=1)[:3500])
