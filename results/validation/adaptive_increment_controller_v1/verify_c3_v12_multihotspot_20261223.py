#!/usr/bin/env python3
"""Offline verification of C3 V12 R3 multi-hotspot receiver around central hole."""
import json, math, sys, time
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle

HERE = Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1")
REPO = HERE.parents[2]
sys.path.insert(0, str(HERE))
import autonomous_driver_abaqus as drv
import adaptive_increment_controller as aic

SNAP = HERE / "autonomous_driver_v1_evidence/case3_real_v21disc4l0_r2/attempts/cycle15_att01_h0/mesh_damage_snapshot.json"
CFG = HERE / "autonomous_driver_configs/case3_v12.json"
OUT_JSON = HERE / "C3_V21DISC4L0_R3_MULTIHOTSPOT_PREVIEW_20261223.json"
OUT_PNG = HERE / "C3_V21DISC4L0_R3_MULTIHOTSPOT_PREVIEW_20261223.png"

def main():
    s = json.loads(SNAP.read_text()); cfg = json.loads(CFG.read_text())
    l0 = float(cfg["l0_mm"])
    nodes = {int(n[0]): (float(n[1]), float(n[2])) for n in s["nodes"]}
    quads = {int(q[0]): [int(x) for x in q[1:]] for q in s["quads"]}
    tris = {int(t[0]): [int(x) for x in t[1:]] for t in s["tris"]}
    d_node = {int(r[0]): float(r[1]) for r in s["d_node"]}
    d_elem = {int(r[0]): float(r[1]) for r in s["d_elem"]}
    n_top = {n for n, xy in nodes.items() if abs(xy[1] - 120.0) < 1e-6}
    n_bottom = {n for n, xy in nodes.items() if abs(xy[1]) < 1e-6}
    n_pin = {n for n, xy in nodes.items() if abs(xy[0]) < 1e-6 and abs(xy[1]) < 1e-6}
    mesh = aic.MeshModel(nodes=nodes, quads=quads, tris=tris, n_top=n_top, n_bottom=n_bottom,
                         n_pin=n_pin, elem_levels={eid: 0 for eid in list(quads)+list(tris)},
                         parent_map={}, hanging_ties=[], slit_y=70.0, slit_a0=10.0)
    gp_h = {(eid, gp): 0.0 for eid in quads for gp in range(1, 5)}
    gp_h.update({(eid, 1): 0.0 for eid in tris})
    donor = aic.CommittedState(
        ext_step=15, remesh_cycle=15, u_ext_mm=float(s["u2_mm"]),
        u_disp={n: (0.0, 0.0) for n in nodes}, d_node=d_node, d_elem=d_elem, gp_h=gp_h,
        d_lb=dict(d_node), d_ub={n: 1.0 for n in nodes}, rf2_kN=float(s["rf2_kN"]),
        rf2_top_kN=float(s["rf2_kN"]), rf2_bot_kN=float(s["rf2_kN"]),
        e_elastic_kNmm=0.05836728457801936, e_fracture_kNmm=0.12259821222198918, mesh=mesh)
    hotspots = drv.detect_damage_hotspots(donor, cfg, 16)
    t0=time.time(); ref_out, info = drv.build_red_green_receiver(donor, cfg, 16); dt=time.time()-t0
    rnodes={int(k):(float(v[0]),float(v[1])) for k,v in ref_out["nodes"].items()}
    rquads={int(k):[int(x) for x in v] for k,v in ref_out["quads"].items()}
    rtris={int(k):[int(x) for x in v] for k,v in ref_out["tris"].items()}
    hc=next(v for v in cfg["geometry"]["voids"] if v["name"]=="central_hole")
    hx,hy,rr=float(hc["x"]),float(hc["y"]),float(hc["r"])
    def hmap(nodes_,quads_,tris_):
        out={}
        for eid,conn in list(quads_.items())+list(tris_.items()):
            pts=[nodes_[int(k)] for k in conn]; m=len(pts)
            area=abs(sum(pts[i][0]*pts[(i+1)%m][1]-pts[(i+1)%m][0]*pts[i][1] for i in range(m)))/2
            out[eid]=math.sqrt(area)/l0
        return out
    h0=hmap(nodes,quads,tris); h1=hmap(rnodes,rquads,rtris)
    ring_lo=rr-1e-9; ring_hi=rr+6*l0+1e-9
    def ring_bad(nodes_,quads_,tris_,hmap, dn):
        coarse=[]
        for eid,conn in list(quads_.items())+list(tris_.items()):
            pts=[nodes_[int(k)] for k in conn]; cx=sum(p[0] for p in pts)/len(pts); cy=sum(p[1] for p in pts)/len(pts)
            r=math.hypot(cx-hx,cy-hy)
            if ring_lo<=r<=ring_hi and max(dn[int(k)] for k in conn)>=0.3 and hmap[eid]>0.5001:
                coarse.append(eid)
        return coarse
    before=ring_bad(nodes,quads,tris,h0,d_node)
    # compute ring coarse all after refinement (new mesh has no nodal d map)
    ring_coarse=0; ring_elems=0
    for eid,conn in list(rquads.items())+list(rtris.items()):
        pts=[rnodes[int(k)] for k in conn]; cx=sum(p[0] for p in pts)/len(pts); cy=sum(p[1] for p in pts)/len(pts)
        if ring_lo<=math.hypot(cx-hx,cy-hy)<=ring_hi:
            ring_elems+=1
            if h1[eid]>0.5001: ring_coarse+=1
    out={"schema":"C3_R3_MULTIHOTSPOT_OFFLINE_PREVIEW_V1",
         "source_cycle":15,"cycle":16,"runtime_sec":round(dt,3),
         "hotspot_count":len(hotspots["hotspots"]),"hotspots":hotspots["hotspots"],
         "before_elems":len(quads)+len(tris),"after_elems":len(rquads)+len(rtris),
         "before_ring_coarse_damage_count":len(before),"after_ring_elem_count":ring_elems,
         "after_ring_coarse_count":ring_coarse,
         "h_guard_after":info["donor_h_guard"]["after"],
         "refinement_iterations":info["refinement_iterations"],
         "hotspot_guards":info["multi_hotspot"]["hotspot_guards"],
         "multi_hotspot":info["multi_hotspot"]}
    OUT_JSON.write_text(json.dumps(out,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    # preview central hole zoom h/l0
    def segs(quads_,tris_,nodes_):
        ss=[]
        for conn in list(quads_.values())+list(tris_.values()):
            ids=[int(x) for x in conn]
            for i in range(len(ids)): ss.append([nodes_[ids[i]],nodes_[ids[(i+1)%len(ids)]]])
        return ss
    fig,axs=plt.subplots(1,2,figsize=(16,7),dpi=150)
    vals=[h1[e] for e in list(rquads)+list(rtris)]
    polys=[[rnodes[int(k)] for k in conn] for conn in list(rquads.values())+list(rtris.values())]
    for ax,show_discs in [(axs[0],False),(axs[1],True)]:
        pc=PolyCollection(polys,array=np.asarray(vals),cmap="viridis",norm=Normalize(0,1.6),edgecolors="#333333",linewidths=0.12)
        ax.add_collection(pc)
        ax.add_patch(Circle((hx,hy),rr,facecolor="white",edgecolor="#222222",linewidth=1.4,zorder=5))
        ax.plot(float(s["tip_xy_mm"][0]),float(s["tip_xy_mm"][1]),marker="*",color="#ff2d2d",markersize=16,zorder=8)
        if show_discs:
            R=float(hotspots["disc_radius_mm"])*4.0
            # draw representative outline of hotspot union bbox/centroid not every circle: draw each 9th dam node 4l0 circle
            pts=hotspots["_node_centers"][::25]
            for ox,oy in pts:
                ax.add_patch(Circle((ox,oy),R,fill=False,edgecolor="#d62728",linewidth=0.5,alpha=0.7))
        ax.set_xlim(hx-20,hx+22); ax.set_ylim(hy-18,hy+24); ax.set_aspect("equal")
        ax.set_title("C3 R3 refined receiver h/l0 around central hole" + (" + 4*l0 discs" if show_discs else ""))
    fig.colorbar(pc,ax=axs,fraction=0.025,label="h/l0")
    fig.tight_layout(); fig.savefig(OUT_PNG,bbox_inches="tight")
    print(json.dumps(out,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
