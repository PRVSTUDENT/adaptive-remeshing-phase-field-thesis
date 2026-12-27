#!/usr/bin/env python3
"""Harvest Case1 R3 1431579 and Case3 R3 1431565 final states."""
from __future__ import annotations
import csv,gzip,hashlib,json,math
from pathlib import Path
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
def log_event_map(ev):
 out={}
 for ln in (ev/"driver.log.jsonl").read_text(encoding="utf-8",errors="replace").splitlines():
  try: j=json.loads(ln)
  except Exception: continue
  if j.get("event")=="cycle_attempt_metrics" and j.get("attempt_id"):
   out[j["attempt_id"]]=j
 return out
def crack_path(snap,holes):
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; de={int(x[0]):float(x[1]) for x in snap["d_elem"]}
 conn={**quads,**tris}; good={e for e,v in de.items() if v>=0.5}
 em=defaultdict(list)
 for e in good:
  c=conn[e]
  for i in range(len(c)):
   a,b=c[i],c[(i+1)%len(c)]; em[(a,b) if a<b else (b,a)].append(e)
 adj=defaultdict(set)
 for es in em.values():
  for a in es:
   for b in es:
    if a!=b: adj[a].add(b)
 seen=set(); comps=[]
 for e in sorted(good):
  if e in seen: continue
  st=[e]; seen.add(e); comp=[]
  while st:
   z=st.pop(); comp.append(z)
   for nb in adj[z]:
    if nb not in seen: seen.add(nb); st.append(nb)
  comps.append(comp)
 comps.sort(key=len,reverse=True)
 def cen(ids): return (sum(nodes[i][0] for i in ids)/len(ids),sum(nodes[i][1] for i in ids)/len(ids))
 cm=[{"size":len(c),"x_min":round(min(cen(conn[e])[0] for e in c),3),"x_max":round(max(cen(conn[e])[0] for e in c),3),"y_min":round(min(cen(conn[e])[1] for e in c),3),"y_max":round(max(cen(conn[e])[1] for e in c),3)} for c in comps[:5]]
 hi={n:d for n,d in dn.items() if d>=0.5}
 tip=max([(nodes[n][0],nodes[n][1],n,hi[n]) for n in hi],key=lambda x:x[0]) if hi else None
 hd={}
 for name,(cx,cy,r) in holes.items():
  near=[(n,nodes[n],hi[n],math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)-r) for n in hi if math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)<=r+1.5]
  hd[name]={"damaged_nodes_within_1p5mm_rim":len(near),"min_rim_distance_mm":round(min([x[3] for x in near]),4) if near else None,"tip_to_rim_mm":round(math.hypot(tip[0]-cx,tip[1]-cy)-r,3) if tip else None,
            "nearest_node":({"node":int(near[0][0]),"xy":[round(near[0][1][0],3),round(near[0][1][1],3)],"d":round(near[0][2],4),"rim_dist_mm":round(near[0][3],4)} if near else None)}
 return {"damaged_elems_d_ge_0p5":len(good),"damaged_nodes_d_ge_0p5":len(hi),"components_d_ge_0p5":len(comps),"largest_components":cm,
         "tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),int(tip[2]),round(tip[3],4)] if tip else None,"hole_stats":hd}
def render_images(snap,out_prefix,title,sub1,sub2,plate_bounds,figsize=(19.2,10.8)):
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}
 polys=[];dvals=[];edges=set()
 for q in snap["quads"]:
  ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for k in range(4):
   a,b=ids[k],ids[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
 for t in snap["tris"]:
  ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for k in range(3):
   a,b=ids[k],ids[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
 dvals=np.asarray(dvals,float); x0,x1,y0,y1=plate_bounds; w=x1-x0; h=y1-y0
 out={}
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=figsize,dpi=110,facecolor="white"); canvas=FigureCanvasAgg(fig)
  fig.text(0.5,0.955,title,ha="center",va="center",fontsize=23,fontweight="bold")
  fig.text(0.5,0.912,sub1,ha="center",va="center",fontsize=12.5,color="#333333")
  fig.text(0.5,0.878,sub2,ha="center",va="center",fontsize=12.5,color="#333333")
  aspect=h/w; ph=0.65; pw=min(0.60,ph/aspect*0.5); ax=fig.add_axes([0.5-pw/2,0.12,pw,ph]); ax.set_xlim(x0,x1); ax.set_ylim(y0,y1); ax.set_aspect("equal",adjustable="box")
  ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.10 if len(polys)>20000 else 0.12,antialiased=False)); ax.set_title("Final accepted mesh — mesh only",fontsize=17,pad=10); outp=Path(str(out_prefix)+"_mesh_only.png")
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final phase-field damage — damage only",fontsize=17,pad=10)
   cax=fig.add_axes([0.5+pw/2+0.015,0.12,0.015,ph]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=Path(str(out_prefix)+"_damage_only.png")
  canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); out[kind]=outp
 return out
def guard_summary(hist,acc,rej,cutoff,logmap):
 cont=[r for r in rej if int(r["cycle"])>cutoff]
 enlarge=[r for r in cont if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"]
 covhalve=[r for r in cont if r.get("status")=="REJECTED_COVERAGE_GUARD" and r.get("coverage_rollback_policy") not in (None,"enlarge_path_ahead_retry")]
 gatehalve=[r for r in cont if r.get("status")=="REJECTED_GATE_BREACH"]
 snaps=[]
 for r in acc:
  if r.get("snap_exception_applied") or r.get("documented_snap_accept") or r.get("status") in ("ACCEPTED_SNAP_EXCEPTION","ACCEPTED_DOCUMENTED_SNAP"):
   aid=r["attempt_id"]; m=logmap.get(aid,{}); hold=m.get("rf2_hold_end_jump_pct",r.get("rf2_hold_end_jump_pct"))
   crit=r.get("documented_snap_criteria") or {}
   exact=crit.get("rf2_hold_end_jump_pct_exact",hold)
   snaps.append({"cycle":int(r["cycle"]),"attempt_id":aid,"status":r.get("status"),"documented_snap":bool(r.get("documented_snap_accept") or r.get("status")=="ACCEPTED_DOCUMENTED_SNAP"),
     "hold_end_jump_pct_exact":exact,"hold_end_jump_pct_recorded":hold,"hold_gate_pct":5.0,"halving_level":int(r.get("halving_level") or 0),
     "coverage_enlarge_level":int(r.get("coverage_enlarge_level") or 0),"d_healing":int(r.get("d_healing_count") or 0),"h_healing":int(r.get("h_healing_count") or 0),
     "criteria":crit if crit else None})
 return {"continuation_rejected_attempts":len(cont),"history_rejected_attempts":len(rej)-len(cont),"total_rejected_attempts":len(rej),
   "coverage_enlarge_events":len(enlarge),"coverage_enlarge_levels_resulting":[int(r.get("coverage_enlarge_level") or 0)+1 for r in enlarge],
   "coverage_halve_events":len(covhalve),"gate_breach_halve_events":len(gatehalve),
   "gate_breach_halves_to_level":max([int(r.get("halving_level") or 0) for r in acc if int(r["cycle"]) in set(int(x["cycle"]) for x in gatehalve)]+[0]),
   "snap_events":snaps,
   "by_cycle":{str(c):{"attempts":sum(1 for r in rej if int(r["cycle"])==c),"enlarge":sum(1 for r in rej if int(r["cycle"])==c and r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),
     "coverage_halve":sum(1 for r in rej if int(r["cycle"])==c and r.get("status")=="REJECTED_COVERAGE_GUARD" and r.get("coverage_rollback_policy") not in (None,"enlarge_path_ahead_retry")),
     "gate_halve":sum(1 for r in rej if int(r["cycle"])==c and r.get("status")=="REJECTED_GATE_BREACH")} for c in sorted(set(int(r["cycle"]) for r in rej))}}
def cost_split(ev,cutoff):
 cc=list(csv.DictReader((ev/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
 old=[r for r in cc if r.get("kind")=="COARSE_DONOR" or int(r.get("cycle") or 0)<=cutoff]; new=[r for r in cc if r not in old]
 def s(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
 def pack(rs): return {"rows":len(rs),"accepted":sum(1 for r in rs if r.get("accepted")=="true"),"rejected":sum(1 for r in rs if r.get("accepted")!="true"),
   "preprocessing_sec":s(rs,"preprocessing_sec"),"solver_sec":s(rs,"abaqus_solve_sec"),"postprocess_sec":s(rs,"postprocess_sec"),"total_cycle_sec":s(rs,"total_cycle_sec"),
   "rejected_total_cycle_sec":s([r for r in rs if r.get("accepted")!="true"],"total_cycle_sec"),"rejected_solver_sec":s([r for r in rs if r.get("accepted")!="true"],"abaqus_solve_sec")}
 return {"history_through_cycle_%d"%cutoff:pack(old),"continuation_after_cycle_%d"%cutoff:pack(new),"recorded_totals":json.loads((ev/"cycle_cost_breakdown.json").read_text())["totals"]}
def render_overlay(out,title,curves,fixed_pts,thesis_pts,xlim,ylim,zoom_lim,labels):
 fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
 def axplot(ax,zoom):
  ax.plot([p[0] for p in fixed_pts],[p[1] for p in fixed_pts],color="#111111",lw=1.7,label=labels[0])
  ax.plot([p[0] for p in thesis_pts],[p[1] for p in thesis_pts],color="#1f77b4",lw=1.5,label=labels[1])
  for pts,col,lbl in curves: ax.plot([p[0] for p in pts],[p[1] for p in pts],color=col,lw=1.9,label=lbl)
  ax.set_xlim((0,zoom_lim) if zoom else (0,xlim)); ax.set_ylim(0,ylim); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
 a=fig.add_axes([0.07,0.55,0.90,0.36]); axplot(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5,framealpha=0.95)
 b=fig.add_axes([0.07,0.10,0.90,0.36]); axplot(b,True); b.set_title("Peak/post-peak zoom (u2 <= %.5g mm)"%zoom_lim,fontsize=11); b.legend(loc="upper left",fontsize=7.5,framealpha=0.95)
 fig.text(0.5,0.965,title,ha="center",va="center",fontsize=14,fontweight="bold"); canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(out)
# ===== Case1 =====
C1=HERE/"c1_r3_1431579_harvest_20261227"; C1EV=C1/"evidence"; c1sum=json.loads((C1EV/"run_summary.json").read_text()); c1hist=json.loads((C1EV/"full_history.json").read_text())["rows"]
c1acc=[r for r in c1hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; c1rej=[r for r in c1hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]; c1log=log_event_map(C1EV)
prior=HERE/"c1_r2_1431573_harvest_20261226"; prior_csv=prior/"C1_V21DISC4L0_R2_FINAL_RF_u_FROM_ZERO_20261226.csv"
c1_rows=[]
for r in csv.DictReader(prior_csv.open(encoding="utf-8")):
 c1_rows.append({"source":"HISTORY_CC0_C24","cycle":r.get("cycle",""),"attempt_id":r.get("attempt_id",""),"step":r.get("step",""),"increment":r.get("increment",""),"u2_mm":r["u2_mm"],"rf2_kN":r["rf2_kN"]})
new_rows=[]
for r in c1acc:
 if int(r["cycle"])<=24: continue
 p=C1EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))):
  row={"source":"CONTINUATION_ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])}; c1_rows.append(row); new_rows.append(row)
c1_csv=C1/"C1_V21DISC4L0_R3_FINAL_RF_u_FROM_ZERO_20261227.csv"
with c1_csv.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in c1_rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{float(r['u2_mm']):.12g}",f"{float(r['rf2_kN']):.12g}"])
c1_curve=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in c1_rows]
c1_peak=max(c1_curve,key=lambda p:p[1]); c1_term=c1_curve[-1]; c1_final=c1acc[-1]
fixed1_csv=(HERE/"c1_guardfix_final_harvest_20261226/evidence/normal_case1_1430160_rf_u.csv"); fixed1=[(float(r["u2_mm"]),float(r["rf2_kn"])) for r in csv.DictReader(fixed1_csv.open(encoding="utf-8"))]; fixed1_peak=max(fixed1,key=lambda p:p[1])
orig1_hist=json.loads((HERE/"autonomous_driver_v1_evidence/case1_real_v21disc4l0/full_history.json").read_text())["rows"]; orig1_acc=sorted([r for r in orig1_hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"]))
donor1=list(csv.DictReader((HERE/"C1_COARSE_DONOR_RF_u_FROM_ZERO_20261225.csv").open(encoding="utf-8"))); orig1=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in donor1]+[(float(r["u2_end_mm"]),float(r["rf2_end_kN"])) for r in orig1_acc]; orig1_peak=max(orig1,key=lambda p:p[1])
c1_snap=json.loads((C1EV/"attempts"/c1_final["attempt_id"]/"mesh_damage_snapshot.json").read_text()); c1_path=crack_path(c1_snap,{})
c1_path["notch_tip_mm"]=[0.5,0.5]; c1_path["right_edge_exit_mm"]=[c1_path["tip_max_x_d_ge_0p5_node"][0],c1_path["tip_max_x_d_ge_0p5_node"][1]] if c1_path.get("tip_max_x_d_ge_0p5_node") else None
c1_path["path_summary"]="Notch tip (0.5,0.5) -> straight crack along y≈0.5 to right boundary (1.0,0.5); one connected d>=0.5 component (2800 elems), RF2 fell to 0.00128113 kN (0.1653% peak)."
c1_imgs=render_images(c1_snap,C1/"C1_R3_FINAL_cycle30","Case 1 R3 1431579 — COMPLETED_SEVERANCE final state (cycle 30)",
 "u2 0.007725 mm · RF2 0.00128113 kN = 0.1653% of retained peak 0.77496236 kN · severance RF2<=0.038748118 kN YES",
 "24,269 elems · 3 documented snaps (-5.0098/-5.6319/-6.5529%) + 3 classic snaps · healing 0/0 · crack to right edge (1.0,0.5)",plate_bounds=(0,1,0,1))
c1_overlay=C1/"C1_R3_FINAL_RF_u_OVERLAY_20261227.png"
render_overlay(c1_overlay,"Case 1 R3 1431579 RF-u overlay from (0,0): fixed mesh, previous thesis incremental and completed adaptive run",
 [(c1_curve,"#d62728",f"Case1 R3 1431579 (peak {c1_peak[1]:.8f} kN, severed {c1_term[1]:.6f} kN)")],fixed1,orig1,0.0078,0.86,0.0078,
 [f"Fixed mesh 1430160 (peak {fixed1_peak[1]:.6f} kN)",f"Previous thesis incremental 1431138 (peak {orig1_peak[1]:.6f} kN)"])
c1_guard=guard_summary(c1hist,c1acc,c1rej,24,c1log); c1_cost=cost_split(C1EV,24)
c1_snap_nodes=len(c1_snap["nodes"]); c1_q4=len(c1_snap["quads"]); c1_t3=len(c1_snap["tris"])
c1_metrics={"schema":"C1_R3_1431579_HARVEST_V1","date":"2026-12-27","case_id":"case1","pbs":{"job_id":"1431579.mmaster02","job_name":"PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_DOCSNAP_R3","queue":"longq","state":"F","exit_status":0,"walltime":"03:50:59","walltime_sec":13859,"cput":"03:47:47","cput_sec":13667,"exec_host":"mnode005/1","qtime":"2026-12-26 17:52:30","stime":"2026-12-27 00:24:24"},
 "status":c1sum["status"],"termination_reason":c1sum["termination_reason"],"complete_fracture_reached":True,"severed":True,
 "last_accepted_cycle":int(c1_final["cycle"]),"last_accepted_attempt":c1_final["attempt_id"],"last_accepted_status":c1_final["status"],
 "peak":{"solver_increment_rf2_kN":c1_peak[1],"solver_u2_mm":c1_peak[0],"retained_peak_rf2_kN":0.77496236,"fixed_peak_rf2_kN":fixed1_peak[1],"fixed_peak_u2_mm":fixed1_peak[0],"delta_vs_fixed_kN":c1_peak[1]-fixed1_peak[1],"delta_vs_fixed_pct":100*(c1_peak[1]-fixed1_peak[1])/fixed1_peak[1],"previous_thesis_peak_rf2_kN":orig1_peak[1]},
 "final":{"u2_mm":c1_term[0],"rf2_kN":c1_term[1],"pct_of_retained_peak":100*c1_term[1]/0.77496236,"severance_threshold_kN":0.038748118,"severed":c1_term[1]<=0.038748118},
 "guard":c1_guard,"healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in c1hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in c1hist),
   "accepted_d_max":max(int(r.get("d_healing_count") or 0) for r in c1acc),"accepted_h_max":max(int(r.get("h_healing_count") or 0) for r in c1acc)},
 "elements":{"donor":int(c1hist[0].get("elems") or 0),"final_accepted":int(c1_final["elems"]),"final_q4":c1_q4,"final_t3":c1_t3,"final_nodes":c1_snap_nodes,"max_accepted":max(int(r["elems"]) for r in c1acc),"max_rejected":max(int(r["elems"]) for r in c1rej if r.get("elems"))},
 "cost":c1_cost,"rfu":{"csv":str(c1_csv.relative_to(ROOT)).replace("\\","/"),"rows":len(c1_rows),"history_rows":len(c1_rows)-len(new_rows),"continuation_rows":len(new_rows),"peak":list(c1_peak),"terminal":list(c1_term)},
 "crack_path":c1_path,"images":{"mesh_only":str(c1_imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(c1_imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(c1_overlay.relative_to(ROOT)).replace("\\","/")},
 "source_files":{"run_summary_sha256":sha(C1EV/"run_summary.json"),"full_history_sha256":sha(C1EV/"full_history.json"),"snapshot_sha256":sha(C1EV/"attempts"/c1_final["attempt_id"]/"mesh_damage_snapshot.json")}}
(C1/"C1_R3_HARVEST_20261227.json").write_text(json.dumps(c1_metrics,indent=2)+"\n",encoding="utf-8")
# ===== Case3 =====
C3=HERE/"c3_r3_1431565_harvest_20261227"; C3EV=C3/"evidence"; c3sum=json.loads((C3EV/"run_summary.json").read_text()); c3hist=json.loads((C3EV/"full_history.json").read_text())["rows"]
c3acc=[r for r in c3hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; c3rej=[r for r in c3hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]; c3log=log_event_map(C3EV)
donor_obj=json.load(gzip.open(C3EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(c3hist[0].get("cutoff_inc") or 451)
c3_rows=[]
for fr in donor_obj["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 u=float(fr["rp_u"]["999999"][1]); rf=0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])
 c3_rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":u,"rf2_kN":rf})
acc3_rows=[]
for r in c3acc:
 p=C3EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))):
  row={"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])}; c3_rows.append(row); acc3_rows.append(row)
c3_csv=C3/"C3_PEAKB_R3_FINAL_RF_u_FROM_ZERO_20261227.csv"
with c3_csv.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in c3_rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{float(r['u2_mm']):.12g}",f"{float(r['rf2_kN']):.12g}"])
c3_curve=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in c3_rows]
c3_peak=max(c3_curve,key=lambda p:p[1]); c3_term=c3_curve[-1]; c3_final=c3acc[-1]
fixed3=list(csv.DictReader((HERE/"c3_final_harvest_20261226/C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv").open(encoding="utf-8"))); fixed3_pts=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in fixed3]; fixed3_peak=max(fixed3_pts,key=lambda p:p[1])
thesis3=list(csv.DictReader((HERE/"C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv").open(encoding="utf-8"))); thesis3_pts=[(float(r["u2_end_mm"]),float(r["rf2_end_kN"])) for r in thesis3]; thesis3_peak=max(thesis3_pts,key=lambda p:p[1])
c3_snap=json.loads((C3EV/"attempts"/c3_final["attempt_id"]/"mesh_damage_snapshot.json").read_text()); c3_path=crack_path(c3_snap,{"central":(36.5,51.0,10.0),"upper":(20.0,100.0,5.0),"lower":(20.0,20.0,5.0)})
c3_path["central_hole_arrival"]=c3_path["hole_stats"]["central"]["damaged_nodes_within_1p5mm_rim"]>0
c3_path["re_nucleation_point"]=None if not c3_path["central_hole_arrival"] else "see hole_stats"
c3_path["right_edge_exit_y_mm"]=None
c3_path["lower_small_hole_damage"]=c3_path["hole_stats"]["lower"]; c3_path["upper_small_hole_damage"]=c3_path["hole_stats"]["upper"]
c3_path["subthreshold_hole_rim_note"]="Central-hole lower-left rim node 27983 reached d=0.1568 (<0.5; not crack arrival) in rejected cycle12 and triggered coverage halving stop; fixed R4 aligns hole-clearance coverage domain."
c3_path["path_summary"]="Adaptive R3: notch tip (10,70) -> crack tip (31.152,66.355); one connected d>=0.5 component bbox x9.984-31.148,y65.722-70.347; central hole NOT reached (0 d>=0.5 rim nodes; 6.259 mm rim distance); no re-nucleation; no right-edge exit; lower/upper small holes undamaged (0 rim nodes each). Fixed BAND8: upper-left central hole arrival (35.75,60.74,~94deg), re-nucleation lower-right rim (46.3,47), right-edge exit (65.0,43.9), lower small hole damage 57 elems/83 rim nodes, upper intact."
c3_fixed_compare={"central_hole_arrival":{"adaptive_R3":c3_path["central_hole_arrival"],"fixed_1431457":True,"adaptive_note":"tip 6.259 mm from central-hole rim; subthreshold rim node 27983 d=0.1568 only; fixed upper-left arrival ~(35.75,60.74), ~94deg"},
 "re_nucleation_point":{"adaptive_R3":None,"fixed_1431457":"lower-right central-hole rim ~(46.3,47)"},
 "right_edge_exit_y_mm":{"adaptive_R3":None,"fixed_1431457":43.9185879,"fixed_exit_x_mm":65.0},
 "lower_small_hole_damage":{"adaptive_R3_rim_nodes_d_ge_0p5":c3_path["hole_stats"]["lower"]["damaged_nodes_within_1p5mm_rim"],"fixed_1431457_rim_nodes_d_ge_0p5":83,"fixed_cluster_elems_d_ge_0p5":57},
 "upper_small_hole_damage":{"adaptive_R3_rim_nodes_d_ge_0p5":c3_path["hole_stats"]["upper"]["damaged_nodes_within_1p5mm_rim"],"fixed_1431457_rim_nodes_d_ge_0p5":0,"fixed_intact":True}}
c3_imgs=render_images(c3_snap,C3/"C3_R3_FINAL_cycle11","Case 3 R3 1431565 — STOPPED_COVERAGE_GUARD_LIMIT final accepted cycle 11",
 "u2 0.09950595 mm · RF2 2.1199785 kN = 44.5787% of peak 4.7555836 kN · NOT severed (target 0.23777918 kN)",
 "44,469 elems · 6 documented snaps (c6-c11) · healing 0/0 · tip (31.152,66.355) · central hole not yet reached · c12 stopped max coverage halvings 8",plate_bounds=(0,65,0,120))
c3_overlay=C3/"C3_R3_FINAL_RF_u_OVERLAY_20261227.png"
render_overlay(c3_overlay,"Case 3 R3 1431565 RF-u overlay from (0,0): fixed mesh, previous thesis R5 and adaptive R=6*l0",
 [(c3_curve,"#d62728",f"Case3 R3 1431565 R=6*l0 (peak {c3_peak[1]:.7f} kN, stop {c3_term[1]:.7f} kN)")],fixed3_pts,thesis3_pts,0.36,5.1,0.13,
 [f"Fixed Case3 BAND8 1431457 (peak {fixed3_peak[1]:.6f} kN, severed 0.0638%)",f"Previous thesis incremental R5 (peak {thesis3_peak[1]:.6f} kN)"])
c3_guard=guard_summary(c3hist,c3acc,c3rej,6,c3log); c3_cost=cost_split(C3EV,6)
c3_metrics={"schema":"C3_R3_1431565_HARVEST_V1","date":"2026-12-27","case_id":"case3","pbs":{"job_id":"1431565.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R3","queue":"longq","state":"F","exit_status":0,"walltime":"16:23:39","walltime_sec":59019,"cput":"16:12:57","cput_sec":58377,"exec_host":"mnode042/0","qtime":"2026-12-26 12:50:29","stime":"2026-12-26 12:50:33"},
 "status":c3sum["status"],"termination_reason":c3sum["termination_reason"],"complete_fracture_reached":False,"severed":False,
 "last_accepted_cycle":int(c3_final["cycle"]),"last_accepted_attempt":c3_final["attempt_id"],"last_accepted_status":c3_final["status"],
 "peak":{"solver_increment_rf2_kN":c3_peak[1],"solver_u2_mm":c3_peak[0],"gate_endpoint_peak_rf2_kN":4.7555836,"gate_endpoint_u2_mm":0.067865326,"fixed_peak_rf2_kN":fixed3_peak[1],"fixed_peak_u2_mm":fixed3_peak[0],"delta_solver_vs_fixed_kN":c3_peak[1]-fixed3_peak[1],"delta_solver_vs_fixed_pct":100*(c3_peak[1]-fixed3_peak[1])/fixed3_peak[1],"delta_endpoint_vs_fixed_kN":4.7555836-fixed3_peak[1],"previous_thesis_peak_rf2_kN":thesis3_peak[1]},
 "final":{"u2_mm":c3_term[0],"rf2_kN":c3_term[1],"pct_of_gate_peak":100*c3_term[1]/4.7555836,"pct_of_solver_peak":100*c3_term[1]/c3_peak[1],"severance_threshold_kN":0.23777918,"severed":c3_term[1]<=0.23777918},
 "guard":c3_guard,"healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in c3hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in c3hist),"accepted_d_max":max(int(r.get("d_healing_count") or 0) for r in c3acc),"accepted_h_max":max(int(r.get("h_healing_count") or 0) for r in c3acc)},
 "elements":{"donor":int(c3hist[0].get("elems") or 0),"final_accepted":int(c3_final["elems"]),"final_q4":len(c3_snap["quads"]),"final_t3":len(c3_snap["tris"]),"final_nodes":len(c3_snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in c3acc),"max_rejected":max(int(r["elems"]) for r in c3rej if r.get("elems"))},
 "cost":c3_cost,"rfu":{"csv":str(c3_csv.relative_to(ROOT)).replace("\\","/"),"rows":len(c3_rows),"donor_rows":len(c3_rows)-len(acc3_rows),"accepted_rows":len(acc3_rows),"peak":list(c3_peak),"terminal":list(c3_term)},
 "crack_path":c3_path,"fixed_comparison":c3_fixed_compare,"images":{"mesh_only":str(c3_imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(c3_imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(c3_overlay.relative_to(ROOT)).replace("\\","/")},
 "source_files":{"run_summary_sha256":sha(C3EV/"run_summary.json"),"full_history_sha256":sha(C3EV/"full_history.json"),"snapshot_sha256":sha(C3EV/"attempts"/c3_final["attempt_id"]/"mesh_damage_snapshot.json")}}
(C3/"C3_R3_HARVEST_20261227.json").write_text(json.dumps(c3_metrics,indent=2)+"\n",encoding="utf-8")
# markdown reports
c1_md=f"""# Case 1 R3 1431579 final harvest

- PBS **1431579.mmaster02**: F Exit0 longq, walltime **03:50:59** (13859 s), cput 03:47:47.
- Termination: **{c1sum['status']}** (`{c1sum['termination_reason']}`); complete fracture **YES** (RF2<=0.038748118 kN).
- Last accepted **cycle 30** `cycle30_att01_h0_r7`: u2 **0.007725 mm**, RF2 **0.00128113 kN**, **0.1653%** of retained peak **0.77496236 kN**.
- Peak: **0.77496236 kN** at u2 **0.0060690843 mm**; versus fixed 1430160 peak 0.79323279 kN: **-0.01827043 kN (-2.3033%)**; previous thesis incremental 1431138 peak 0.75308335 kN.
- Guard continuation c25-c30: **10 coverage enlargements** (levels 1,2 each cycle c25-c29), **1 coverage halving** (c29), **3 gate-breach halvings** to h1; 14 continuation rejects + 16 prior = 30 total.
- Documented snaps: c25 -5.00982141%, c26 -5.6319397%, c27 -6.55290665% (exact); classic snap exceptions c28 -7.55072574%, c29 -12.03195815%, c30 -30.19553766%. Healing 0/0 all rows.
- Elements: donor 3,718; final/max accepted **24,269** (7,807 Q4 + 16,462 T3, 16,197 nodes); max rejected 23,830.
- Cost: history through c24 **11242.624 s** (41 rows incl donor/accepted/prior rejects); continuation after c24 **13850.071 s** (20 rows, 6 accepted, 14 rejected; solver 12694.191 s; rejected 9966.640 s); recorded total **25092.696 s**.
- Crack path: notch tip (0.5,0.5) -> right boundary exit **(1.0,0.5)**; one connected d>=0.5 component (2,800 elems, bbox x0.496-0.999,y0.468-0.524).
- Artifacts: `{c1_csv.name}`, `{c1_overlay.name}`, `{c1_imgs['mesh_only'].name}`, `{c1_imgs['damage_only'].name}`.
"""
(C1/"C1_R3_HARVEST_20261227.md").write_text(c1_md,encoding="utf-8")
c3_md=f"""# Case 3 R3 1431565 final harvest

- PBS **1431565.mmaster02**: F Exit0 longq, walltime **16:23:39** (59019 s), cput 16:12:57.
- Termination: **{c3sum['status']}** (`{c3sum['termination_reason']}`) at cycle 12 attempt 12 h8; NOT severed (target RF2<=0.23777918 kN).
- Last accepted **cycle 11** `cycle11_att06_h2_r3` (ACCEPTED_DOCUMENTED_SNAP): u2 **0.099505951 mm**, RF2 **2.1199785 kN**, **44.5787%** of gate peak 4.7555836 kN (43.5151% solver peak).
- Peak: solver increment **4.8718279 kN** at u2 **0.067725638 mm**; gate endpoint **4.7555836 kN** at 0.067865326 mm. Versus fixed BAND8 1431457 peak 4.820729 kN at 0.07055151 mm: solver **+0.0510989 kN (+1.0600%)**, endpoint **-0.0651454 kN (-1.3513%)**; previous thesis R5 peak 4.0531747 kN.
- Guard continuation after c6: **18 coverage enlargements** (levels 1,2,3), **15 coverage halvings** (max 9 at c12 to h8), 0 gate halvings; 33 continuation rejects + 15 prior = 48 total. Cycle12 stopped on invariant single central-hole rim node 27983 d=0.1568 outside refined at h8.
- Documented snaps (all c6-c11 accepted): c6 -5.15512308% (history), c7 -5.92811172%, c8 -7.56697288%, c9 -8.42932212%, c10 -8.68535239%, c11 -8.52982435%. Healing 0/0.
- Elements: donor 6,954; final/max accepted **44,469** (23,756 Q4 + 20,713 T3, 34,342 nodes); max rejected 47,248.
- Cost: history through c6 **11356.019 s** (22 rows, 7 accepted incl donor, 15 rejected); continuation after c6 **59013.018 s** (38 rows, 5 accepted, 33 rejected; solver 36278.777 s; rejected 52837.602 s); recorded total **70369.037 s**.
- Crack path and fixed comparison: adaptive tip **(31.152,66.355)** at c11; one connected component bbox x9.984-31.148,y65.722-70.347. **Central-hole arrival: NO** (0 rim nodes d>=0.5, tip 6.259 mm from rim; fixed arrived upper-left ~(35.75,60.74) ~94deg). **Re-nucleation: NONE** (fixed lower-right rim ~(46.3,47)). **Right-edge exit y: N/A** (fixed at x65.0,y43.9186). **Lower small hole damage: 0** rim nodes (fixed 57 elems/83 rim nodes); **upper small hole damage: 0** (fixed intact 0).
- Corrected continuation **Case3 R4 1431590 R longq** submitted immediately from c11 with coverage hole-clearance alignment (offline verified node27983 excluded transparently, outside-refined=0; tests 2/2; no gate weakening).
- Artifacts: `{c3_csv.name}`, `{c3_overlay.name}`, `{c3_imgs['mesh_only'].name}`, `{c3_imgs['damage_only'].name}`.
"""
(C3/"C3_R3_HARVEST_20261227.md").write_text(c3_md,encoding="utf-8")
print(json.dumps({"c1":{"peak":c1_peak,"final":c1_term,"guard":c1_guard,"cost":c1_cost,"rfu_rows":len(c1_rows),"crack":c1_path},"c3":{"peak":c3_peak,"final":c3_term,"guard":c3_guard,"cost":c3_cost,"rfu_rows":len(c3_rows),"crack":c3_path,"fixed_compare":c3_fixed_compare}},indent=2)[:9000])
