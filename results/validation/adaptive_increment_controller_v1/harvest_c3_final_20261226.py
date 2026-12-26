#!/usr/bin/env python3
"""Harvest final Case3 Variant B continuation 1431555 and completed fixed Case3 1431457."""
from __future__ import annotations
import csv,gzip,hashlib,json,math,re
from pathlib import Path
from collections import defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1")
HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
VB=HERE/"autonomous_driver_v1_evidence/case3_real_v21disc6l0_peakb_guardfix"
VBP=HERE/"autonomous_driver_v1_evidence/case3_real_v21disc6l0_peakb"
FIX=HERE/"autonomous_driver_v1_evidence/case3_fixed_1431457_final"
OUT=HERE/"c3_final_harvest_20261226"
OUT.mkdir(parents=True,exist_ok=True)
R5_CSV=HERE/"C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv"
VA_CSV=HERE/"c3_peaka_harvest_20261225/C3_V21DISC4L0_PEAKA_RF_u_from_zero_20261225.csv"
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
def load_csv_pts(p,kind):
 pts=[]
 for r in csv.DictReader(Path(p).open(encoding="utf-8")):
  if kind=="r5":
   if not r.get("u2_end_mm") or not r.get("rf2_end_kN"): continue
   pts.append((float(r["u2_end_mm"]),float(r["rf2_end_kN"])))
  else: pts.append((float(r["u2_mm"]),float(r["rf2_kN"])))
 return pts
def render_2image_from_snapshot(snap,out_prefix,title,sub1,sub2,expected_elems,nodes_key="nodes",quads_key="quads",tris_key="tris",dmap_key="d_elem"):
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap[nodes_key]}
 dmap={int(r[0]):float(r[1]) for r in snap.get(dmap_key,[])}
 polys=[];dvals=[];edges=set();q=snap[quads_key];t=snap[tris_key]
 for e in q:
  eid=int(e[0]); ids=[int(x) for x in e[1:]]
  polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid,0.0))
  for k in range(len(ids)):
   a,b=ids[k],ids[(k+1)%len(ids)]; edges.add((a,b) if a<b else (b,a))
 for e in t:
  eid=int(e[0]); ids=[int(x) for x in e[1:]]
  polys.append([nodes[i] for i in ids]); dvals.append(dmap.get(eid,0.0))
  for k in range(len(ids)):
   a,b=ids[k],ids[(k+1)%len(ids)]; edges.add((a,b) if a<b else (b,a))
 assert len(polys)==expected_elems,(len(polys),expected_elems)
 dvals=np.asarray(dvals,dtype=float); segs=[[nodes[a],nodes[b]] for a,b in edges]
 paths={}
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(19.2,10.8),dpi=100,facecolor="white"); canvas=FigureCanvasAgg(fig)
  fig.text(0.5,0.955,title,ha="center",va="center",fontsize=23,fontweight="bold")
  fig.text(0.5,0.912,sub1,ha="center",va="center",fontsize=12.5,color="#333333")
  fig.text(0.5,0.878,sub2,ha="center",va="center",fontsize=12.5,color="#333333")
  ax=fig.add_axes([0.30,0.135,0.32,0.635]); ax.set_xlim(0,65); ax.set_ylim(0,120)
  ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12)
  ax.set_xticks([0,32.5,65]); ax.set_yticks([0,60,120]); ax.tick_params(labelsize=10)
  for sp in ax.spines.values(): sp.set_linewidth(1.0); sp.set_color("#111111")
  if kind=="mesh_only":
   ax.add_collection(LineCollection(segs,colors="#2b2b2b",linewidths=0.16,antialiased=False))
   ax.set_title("Final adaptive mesh — mesh only",fontsize=17,pad=10)
   outp=OUT/f"{out_prefix}_mesh_only.png"
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False)
   ax.add_collection(pc); ax.set_title("Final phase-field damage — damage only",fontsize=17,pad=10)
   cax=fig.add_axes([0.66,0.135,0.015,0.635]); cb=fig.colorbar(pc,cax=cax)
   cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d",fontsize=12)
   outp=OUT/f"{out_prefix}_damage_only.png"
  canvas.draw(); arr=np.asarray(canvas.buffer_rgba())[:,:,:3]
  assert arr.shape==(1080,1920,3); Image.fromarray(arr).save(outp); paths[kind]=outp
 return paths,{"nodes":len(nodes),"elems":len(polys),"q4":len(q),"t3":len(t),"d_min":float(dvals.min()),"d_max":float(dvals.max())}

def vb_main():
 donor=json.load(gzip.open(VBP/"donor/coarse_donor/odb_extract.json.gz","rt",encoding="utf-8"))
 donor_pts=[]
 for f in donor["steps"][0]["frames"]:
  if int(f["increment"])>451: continue
  u=float(f["rp_u"]["999999"][1]); rf=float(f["rp_rf"]["999999"][1])
  if int(f["increment"])==0: rf=0.0
  donor_pts.append((int(f["increment"]),u,rf))
 acc_attempts=[("c1","cycle01_att01_h0",VBP),("c2","cycle02_att02_h1",VBP),("c3","cycle03_att02_h1",VBP),("c4","cycle04_att06_h5",VBP),
               ("c5","cycle05_att06_h3_r2",VB),("c6","cycle06_att04_h3_r2",VB)]
 rows=[]; percyc=[]; full=[(u,rf) for _,u,rf in donor_pts]
 for cyc,att,base in acc_attempts:
  p=base/"attempts"/att/"rf_u_increments.csv"
  rr=list(csv.DictReader(p.open(encoding="utf-8"))); mx=max(rr,key=lambda x:float(x["rf2_kN"]))
  percyc.append({"cycle":int(cyc[1:]),"attempt_id":att,"max_rf2_kN":float(mx["rf2_kN"]),"max_u2_mm":float(mx["u2_mm"]),
                 "max_step":int(mx["step"]),"max_increment":int(mx["increment"]),"rows":len(rr)})
  for x in rr:
   rows.append({"cycle":int(cyc[1:]),"attempt_id":att,"step":int(x["step"]),"increment":int(x["increment"]),
                "u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
   full.append((float(x["u2_mm"]),float(x["rf2_kN"])))
 csvp=OUT/"C3_V21DISC6L0_FINAL_RF_u_from_zero_20261226.csv"
 with csvp.open("w",newline="",encoding="utf-8") as fh:
  w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
  for inc,u,rf in donor_pts: w.writerow(["donor_coarse_inc",0,"coarse_donor",1,inc,f"{u:.12g}",f"{rf:.12g}"])
  for r in rows: w.writerow(["accepted_cycle_increment",r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
 peak=max(full,key=lambda p:p[1]); assert abs(peak[1]-4.8718279)<1e-7,peak
 # final snapshot / history
 hist=json.loads((VB/"full_history.json").read_text())["rows"]
 acc=sorted([r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"]))
 rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
 final=acc[-1]; assert final["attempt_id"]=="cycle06_att04_h3_r2"
 snap=json.loads((VB/"attempts/cycle06_att04_h3_r2/mesh_damage_snapshot.json").read_text())
 nq=len(snap["quads"]); nt=len(snap["tris"])
 images,geom=render_2image_from_snapshot(snap,"C3_V21DISC6L0_FINAL_cycle06",
   "Case 3 Variant B guard-fixed continuation — final accepted state (cycle 6)",
   "Documented-snap accepted · u2 0.071380951 mm · RF2 3.9014177 kN · 82.04% of endpoint peak · advance 0.0015625 mm",
   f"17,620 elements ({nq:,} Q4 + {nt:,} T3) · 3/3 holes untouched · healing 0/0 · stopped cycle 7 coverage guard limit · not severed",17620)
 # fix sub2 with actual q4/t3
 # crack path metrics on final snapshot
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dm={int(r[0]):float(r[1]) for r in snap["d_elem"]}
 def cen(e,conn): return (sum(nodes[n][0] for n in conn)/len(conn),sum(nodes[n][1] for n in conn)/len(conn))
 good=set()
 for e in snap["quads"]+snap["tris"]:
  eid=int(e[0]);
  if dm.get(eid,0)>=0.5: good.add(eid)
 edge_map=defaultdict(list); allconn={}
 for e in snap["quads"]: allconn[int(e[0])]=[int(x) for x in e[1:]]
 for e in snap["tris"]: allconn[int(e[0])]=[int(x) for x in e[1:]]
 for eid in good:
  con=allconn[eid]
  for i in range(len(con)):
   a,b=con[i],con[(i+1)%len(con)]; edge_map[(a,b) if a<b else (b,a)].append(eid)
 adj=defaultdict(set)
 for es in edge_map.values():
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
 comp_meta=[]
 for comp in comps[:5]:
  cs=[cen(e,allconn[e]) for e in comp]
  comp_meta.append({"size":len(comp),"x_min":round(min(x for x,y in cs),3),"x_max":round(max(x for x,y in cs),3),
                    "y_min":round(min(y for x,y in cs),3),"y_max":round(max(y for x,y in cs),3)})
 # nodal damage max from elems
 nd={}
 for eid,v in dm.items():
  for n in allconn[eid]:
   if v>nd.get(n,0.0): nd[n]=v
 hi=[(nodes[n][0],nodes[n][1],n,nd[n]) for n in nd if nd[n]>=0.5]
 tip=max(hi,key=lambda p:p[0])
 holes={"central":[36.5,51.0,10.0],"upper":[20.0,100.0,5.0],"lower":[20.0,20.0,5.0]}
 hole_damage={}
 for name,(cx,cy,r) in holes.items():
  near=[(n,nodes[n],nd[n],math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)-r) for n in nd if nd[n]>=0.5 and math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)<=r+1.5]
  hole_damage[name]={"damaged_nodes_within_1p5mm_rim":len(near),"min_rim_distance_mm":round(min([x[3] for x in near]),4) if near else None,
                     "tip_to_hole_rim_mm":round(math.hypot(tip[0]-cx,tip[1]-cy)-r,3)}
 vb_path={"final_tip_max_x_d_ge_0p5":[tip[0],tip[1]],"final_guard_tip_mm":[18.140927174,69.526264068],
          "final_tip_mesh_snapshot_vs_guard_note":"Mesh snapshot max-x damaged node is (18.217933,69.452602) at d>=0.5; guard centroid tip is (18.140927,69.526264). Both remain >15 mm from central-hole rim.",
          "damaged_node_count_d_ge_0p5":len(hi),
          "damaged_components_d_ge_0p5":len(comps),"largest_components":comp_meta,"hole_damage":hole_damage,
          "accepted_tips":[[int(r["cycle"]),float(r["tip_x_mm"]),float(r["tip_y_mm"])] for r in acc],
          "central_hole_arrived":bool(hole_damage["central"]["damaged_nodes_within_1p5mm_rim"]>0),
          "note":"No central-hole arrival/re-nucleation on Variant B; crack remains notch-tip initiated at x~18.14,y~69.53; all holes untouched."}
 # history summary
 by_cycle=defaultdict(lambda:{"rejections":0,"halve":0,"enlarge":0,"levels":[]})
 for r in rej:
  c=int(r["cycle"]); e=by_cycle[c]; e["rejections"]+=1; e["levels"].append(int(r["halving_level"]))
  pol=r.get("coverage_rollback_policy")
  if pol=="enlarge_path_ahead_retry": e["enlarge"]+=1
  else: e["halve"]+=1
 for c,e in by_cycle.items():
  e["halving_level_min"]=min(e["levels"]); e["halving_level_max"]=max(e["levels"])
  ar=next((r for r in acc if int(r["cycle"])==c),None)
  e["accepted_attempt"]=ar["attempt_id"] if ar else None; e["accepted_halving_level"]=int(ar["halving_level"]) if ar else None
 # new continuation job cost (cycles>=5)
 cc=list(csv.DictReader((VB/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
 new=[r for r in cc if r["kind"]=="CYCLE_ATTEMPT" and int(r["cycle"])>=5]
 def sumk(rs,k): return round(sum(float(x[k]) for x in rs),3)
 cj=json.loads((VB/"cycle_cost_breakdown.json").read_text())["totals"]
 cost_new={"attempts":len(new),"preprocessing_sec":sumk(new,"preprocessing_sec"),"solver_sec":sumk(new,"abaqus_solve_sec"),
           "postprocess_sec":sumk(new,"postprocess_sec"),"total_cycle_sec":sumk(new,"total_cycle_sec"),
           "rejected_total_cycle_sec":sumk([r for r in new if r["accepted"]=="false"],"total_cycle_sec")}
 pbs={"job_id":"1431555.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R2","queue":"longq","state":"F","exit_status":0,
      "walltime":"03:04:37","walltime_sec":11077,"cput":"03:02:06","mem_kb":29950652,"exec_host":"mnode053/0",
      "qtime":"2026-12-26 07:35:45 local","stime":"2026-12-26 07:35:48 local"}
 # final summary
 vb={
  "schema":"C3_V21DISC6L0_FINAL_HARVEST_V1","date":"2026-12-26","pbs":pbs,
  "status":"STOPPED_COVERAGE_GUARD_LIMIT","termination_reason":"COVERAGE_GUARD_MAX_HALVINGS_8_PRESERVE_FOR_REVIEW",
  "complete_fracture_reached":False,"severed":False,
  "accepted_cycles_total_history":6,"accepted_cycles_this_continuation":2,"last_accepted_cycle":6,"last_accepted_attempt":final["attempt_id"],
  "last_accepted_status":final["status"],"final_u2_mm":0.071380951,"final_rf2_kN":3.9014177,
  "final_rf2_pct_of_gate_peak":82.0387,"final_rf2_pct_of_solver_peak":100.0*3.9014177/4.8718279,
  "peak_retained":{"solver_increment_kN":4.8718279,"solver_u2_mm":0.067725638,"solver_cycle":3,"solver_step":2,"solver_increment":6,
                   "endpoint_kN":4.7555836,"endpoint_u2_mm":0.067865326,"endpoint_cycle":3},
  "rejected_attempts_total_history":24,"rejected_attempts_this_continuation":17,
  "rejected_by_cycle":{str(k):v for k,v in sorted(by_cycle.items())},
  "guard_counts":{"halve_policy_rejections":sum(1 for r in rej if r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),
                  "enlarge_policy_rejections":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),
                  "enlarge_events":2,"enlarge_levels_used":[1,2]},
  "accepted_cycles":[{k:r.get(k) for k in ("cycle","attempt_id","status","u2_end_mm","rf2_end_kN","rf2_pct_of_peak","advance_mm","halving_level","coverage_enlarge_level","elems","q4","t3","n_nodes","d_healing_count","h_healing_count","snap_exception_applied","documented_snap_accept","severance_reached","tip_x_mm","tip_y_mm")} for r in acc],
  "healing":{"d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},
  "snaps":{"strict_snap_exception_applied_count":sum(1 for r in hist if r.get("status")=="ACCEPTED_SNAP_EXCEPTION"),
           "documented_snap_accept_count":sum(1 for r in hist if r.get("status")=="ACCEPTED_DOCUMENTED_SNAP"),
           "documented_snap_accept_cycle":6,"documented_snap_accept_criteria":final.get("documented_snap_criteria"),
           "note":"No strict snap exception accepted; cycle 6 accepted under documented_snap_accept policy with hold jump -5.1551%, healing 0/0, RF2 falling."},
  "elements":{"donor":6954,"accepted_cycle_elems":[int(r["elems"]) for r in acc],"accepted_range":[min(int(r["elems"]) for r in acc),max(int(r["elems"]) for r in acc)],
              "peak_cycle3_elems":9185,"c5_enlarge2_elems":16252,"final_cycle6_elems":17620,"final_q4":geom["q4"],"final_t3":geom["t3"],"final_nodes":geom["nodes"],
              "cycle7_rejected_elems":19139},
  "cost":{"pbs_walltime_sec":11077,"pbs_cput_sec":10926,"continuation_new_attempts_cycles5_7":cost_new,
          "recorded_history_totals":cj,"note":"recorded_history_totals include inherited accepted prefix c1-c4 from initial Variant B job; continuation_new_attempts covers 19 attempts in cycles5-7 this job."},
  "crack_path":vb_path,"rfu_csv_rows":len(donor_pts)+len(rows),"rfu_peak":list(peak),"rfu_file":str(csvp.relative_to(ROOT)).replace("\\","/"),
  "images":{k:str(v.relative_to(ROOT)).replace("\\","/") for k,v in images.items()},"mesh_geometry":geom,
 }
 (OUT/"C3_V21DISC6L0_FINAL_HARVEST_20261226.json").write_text(json.dumps(vb,indent=2)+"\n",encoding="utf-8")
 return vb,full,csvp,images,geom

def fixed_main():
 lines=(FIX/"PK_NORM_R3_CASE3_BAND8_EQ.dat").read_text(encoding="utf-8",errors="replace").splitlines()
 pts=[]
 for i,line in enumerate(lines):
  if "NODE FOOT-  U2" in line and "RF2" in line:
   for j in range(i+1,min(i+8,len(lines))):
    m=re.match(r"\s*999999\s+([-+0-9.Ee]+)\s+([-+0-9.Ee]+)",lines[j])
    if m: pts.append((float(m.group(1)),float(m.group(2)))); break
 full=[(0.0,0.0)]+pts
 pk=max(full,key=lambda p:p[1]); term=full[-1]
 assert abs(pk[1]-4.820729)<1e-6 and abs(term[1]-0.0030734671)<1e-9
 csvp=OUT/"C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv"
 with csvp.open("w",newline="",encoding="utf-8") as fh:
  w=csv.writer(fh); w.writerow(["increment","u2_mm","rf2_kN"])
  w.writerow([0,0.0,0.0])
  for idx,(u,rf) in enumerate(pts,start=1): w.writerow([idx,f"{u:.12g}",f"{rf:.12g}"])
 # mesh+fields
 nodes={}; elems={}; mode=None
 with (FIX/"PK_NORMAL_R3_CASE3.inp").open(encoding="utf-8",errors="replace") as f:
  for ln in f:
   s=ln.strip()
   if not s or s.startswith("**"): continue
   if s.startswith("*"):
    u=s.upper()
    if u.startswith("*NODE") and "NSET=ALLNODES" in u: mode="node"
    elif u.startswith("*ELEMENT") and "TYPE=CPE4" in u: mode="elem"
    else: mode=None
    continue
   if mode=="node":
    p=[x.strip() for x in s.split(",")]
    if len(p)>=3:
     try: nodes[int(p[0])]=(float(p[1]),float(p[2]))
     except: pass
   elif mode=="elem":
    p=[x.strip() for x in s.split(",")]
    if len(p)>=5:
     try: elems[int(p[0])]=[int(x) for x in p[1:5]]
     except: pass
 dsum=defaultdict(float); dcnt=defaultdict(int)
 with (FIX/"fields_final.csv").open(encoding="utf-8") as f:
  for r in csv.DictReader(f):
   e=int(r["element"]); dsum[e]+=float(r["value"]); dcnt[e]+=1
 dmap={e:dsum[e]/dcnt[e] for e in dsum}
 assert len(elems)==152876 and len(nodes)==153675
 # render fixed images
 snap={"nodes":[[n,x,y] for n,(x,y) in nodes.items()],
       "quads":[[e,*conn] for e,conn in elems.items()],"tris":[],"d_elem":[[e,v] for e,v in dmap.items()]}
 images,geom=render_2image_from_snapshot(snap,"C3_FIXED_1431457_FINAL",
   "Case 3 fixed BAND8 (1431457) — final completed state",
   "Severed · u2 0.345606 mm · RF2 0.0030734671 kN · 0.0638% of peak 4.820729 kN · Exit0 · 165374 s",
   "152,876 elements (CPE4) · 153,675 nodes · central hole traversed · lower-hole damage cluster · upper hole intact · complete fracture",152876)
 # crack path components
 good={e for e,v in dmap.items() if v>=0.5}
 edge_map=defaultdict(list)
 for e in good:
  con=elems[e]
  for i in range(4):
   a,b=con[i],con[(i+1)%4]; edge_map[(a,b) if a<b else (b,a)].append(e)
 adj=defaultdict(set)
 for es in edge_map.values():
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
 def ecen(e):
  con=elems[e]; return sum(nodes[n][0] for n in con)/4,sum(nodes[n][1] for n in con)/4
 comp_meta=[]
 for c in comps[:6]:
  cs=[ecen(e) for e in c]
  comp_meta.append({"size":len(c),"x_min":round(min(x for x,y in cs),3),"x_max":round(max(x for x,y in cs),3),
                    "y_min":round(min(y for x,y in cs),3),"y_max":round(max(y for x,y in cs),3),
                    "centroid":[round(sum(x for x,y in cs)/len(cs),3),round(sum(y for x,y in cs)/len(cs),3)]})
 nd={}
 for e,v in dmap.items():
  for n in elems[e]:
   if v>nd.get(n,0.0): nd[n]=v
 hi=[(nodes[n][0],nodes[n][1],n,nd[n]) for n in nd if nd[n]>=0.5]
 holes={"central":[36.5,51.0,10.0],"upper":[20.0,100.0,5.0],"lower":[20.0,20.0,5.0]}
 hole_stats={}
 for name,(cx,cy,r) in holes.items():
  near=[]
  for n in nodes:
   if nd.get(n,0)<0.5: continue
   x,y=nodes[n]; dist=math.hypot(x-cx,y-cy)-r
   if dist<=1.5:
    near.append({"node":n,"xy":[round(x,3),round(y,3)],"d":round(nd[n],3),"rim_dist_mm":round(dist,4),
                 "angle_deg":round(math.degrees(math.atan2(y-cy,x-cx))%360,2)})
  near.sort(key=lambda z:z["rim_dist_mm"])
  hole_stats[name]={"damaged_nodes_within_1p5mm_rim":len(near),"min_rim_distance_mm":near[0]["rim_dist_mm"] if near else None,
                    "angle_min":min(x["angle_deg"] for x in near) if near else None,"angle_max":max(x["angle_deg"] for x in near) if near else None,
                    "nearest_node":near[0] if near else None}
 tip=max(hi,key=lambda p:p[0])
 fx={
  "schema":"C3_FIXED_1431457_FINAL_HARVEST_V1","date":"2026-12-26",
  "pbs":{"job_id":"1431457.mmaster02","job_name":"PK_NORM_R3_CASE3_BAND8_EQ","queue":"longq","state":"F","exit_status":0,
         "walltime":"45:56:14","walltime_sec":165374,"cput":"45:54:09","mem_kb":7194420,"exec_host":"mnode003/0",
         "qtime":"2026-12-24 13:00:24 local","stime":"2026-12-24 13:00:27 local","sta_completed":True,"exec_record_wall_s":165371.525},
  "peak":{"rf2_kN":pk[1],"u2_mm":pk[0],"index":full.index(pk)},"terminal":{"rf2_kN":term[1],"u2_mm":term[0],
          "rf2_pct_of_peak":100.0*term[1]/pk[1],"complete_fracture_reached":True,"severed":True},
  "curve_points":len(full),"dat_rows":len(pts),"rfu_csv_file":str(csvp.relative_to(ROOT)).replace("\\","/"),
  "source_inputs":{"dat":{"path":"remote: /scratchtemp/pr21vyci/runs/mode1_normal_r3_case3_band8_solve/attempts/pk_norm_r3_case3_band8_eq_1431457.mmaster02/PK_NORM_R3_CASE3_BAND8_EQ.dat","sha256":sha(FIX/"PK_NORM_R3_CASE3_BAND8_EQ.dat"),"bytes":(FIX/"PK_NORM_R3_CASE3_BAND8_EQ.dat").stat().st_size},
                   "sta":{"path":"remote: .../PK_NORM_R3_CASE3_BAND8_EQ.sta","sha256":sha(FIX/"PK_NORM_R3_CASE3_BAND8_EQ.sta"),"bytes":(FIX/"PK_NORM_R3_CASE3_BAND8_EQ.sta").stat().st_size},
                   "inp":{"path":"remote: .../PK_NORMAL_R3_CASE3.inp","sha256":sha(FIX/"PK_NORMAL_R3_CASE3.inp"),"bytes":(FIX/"PK_NORMAL_R3_CASE3.inp").stat().st_size},
                   "fields_final":{"path":"remote: .../final_extract/out_final/fields.csv","sha256":sha(FIX/"fields_final.csv"),"bytes":(FIX/"fields_final.csv").stat().st_size}},
  "mesh":{"nodes":len(nodes),"elements":len(elems),"q4":len(elems),"t3":0},"images":{k:str(v.relative_to(ROOT)).replace("\\","/") for k,v in images.items()},
  "crack_path":{"damaged_elems_d_ge_0p5":len(good),"components_d_ge_0p5":len(comps),"largest_components":comp_meta,
                "tip_max_x_d_ge_0p5_node":[tip[0],tip[1],int(tip[2]),round(tip[3],4)],"hole_stats":hole_stats,
                "path_summary":"Notch tip (10,70) -> upper-left rim of central hole (~x35.75,y60.74, ~94deg) -> traverses central hole -> re-nucleates on lower-right rim (~x46.3,y47) -> propagates to right boundary at (65.0,43.9). Separate lower-pin-hole damage cluster (57 elems at d>=0.5, bbox x15.21-25.34,y14.72-26.15); upper pin hole intact (0 damaged rim nodes)."},
 }
 (OUT/"C3_FIXED_1431457_FINAL_HARVEST_20261226.json").write_text(json.dumps(fx,indent=2)+"\n",encoding="utf-8")
 return fx,full,csvp,images,geom

def main():
 vb,vb_pts,vb_csv,vb_imgs,vb_geom=vb_main()
 fx,fx_pts,fx_csv,fx_imgs,fx_geom=fixed_main()
 r5=load_csv_pts(R5_CSV,"r5"); va=load_csv_pts(VA_CSV,"va")
 vb_curve=[(0.0,0.0)]+vb_pts  # vb_pts already starts donor (0,0), so avoid duplicate
 vb_curve=vb_pts
 # overlay two panels
 fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
 def plot_ax(ax,zoom=False):
  ax.plot([p[0] for p in fx_pts],[p[1] for p in fx_pts],color="#111111",lw=1.7,label="Fixed Case 3 BAND8 1431457 (peak 4.820729 kN, severed 0.0638%)")
  ax.plot([p[0] for p in r5],[p[1] for p in r5],color="#1f77b4",lw=1.4,label="Previous thesis incremental R5 (peak 4.0531747 kN)")
  ax.plot([p[0] for p in va],[p[1] for p in va],color="#2ca02c",lw=1.5,label="Variant A R=4*l0 (peak 4.5216326 kN)")
  ax.plot([p[0] for p in vb_curve],[p[1] for p in vb_curve],color="#d62728",lw=1.9,label="Variant B R=6*l0 guard-fixed c1-c6 (peak 4.8718279 kN, stop 3.9014 kN)")
  if zoom:
   ax.set_xlim(0,0.12); ax.set_ylim(0,5.2)
  else:
   ax.set_xlim(0,max(p[0] for p in fx_pts)*1.03); ax.set_ylim(0,5.25)
  ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11)
  ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.tick_params(labelsize=9)
  for sp in ax.spines.values(): sp.set_linewidth(.9)
 ax1=fig.add_axes([0.07,0.55,0.90,0.36]); plot_ax(ax1,False); ax1.set_title("Full displacement range",fontsize=11); ax1.legend(loc="upper right",fontsize=7.6,framealpha=0.95)
 ax2=fig.add_axes([0.07,0.10,0.90,0.36]); plot_ax(ax2,True); ax2.set_title("Peak region zoom (u2 <= 0.12 mm)",fontsize=11); ax2.legend(loc="upper left",fontsize=7.6,framealpha=0.95)
 fig.text(0.5,0.965,"Case 3 RF-u overlay from (0,0): fixed complete, previous thesis R5, Variant A and Variant B guard-fixed continuation",ha="center",va="center",fontsize=14,fontweight="bold")
 overlay=OUT/"C3_FINAL_RF_u_OVERLAY_20261226.png"
 canvas.draw(); arr=np.asarray(canvas.buffer_rgba())[:,:,:3]; Image.fromarray(arr).save(overlay)
 # Combined MD
 md=f"""# Case 3 final harvest — Variant B continuation 1431555 and fixed BAND8 1431457

## Variant B continuation 1431555
- PBS `{vb['pbs']['job_id']}` `{vb['pbs']['job_name']}`: **F, Exit 0**, queue longq, walltime **03:04:37** (11077 s), cput 03:02:06, mem 29,950,652 kb, mnode053/0; **not severed**.
- Status `{vb['status']}` — `{vb['termination_reason']}` at cycle 7 (9 coverage-guard rejections h0–h8; damage outside refined persisted 7 nodes max d 0.2043 + 16 coarse ahead max h 0.2423 + tip boundary 1.987*l0).
- Accepted cycles total history: **6** (c1–c6; this continuation accepted c5 and c6); rejected total 24 (this continuation 17).
- Final accepted c6 `cycle06_att04_h3_r2` **ACCEPTED_DOCUMENTED_SNAP** (hold jump -5.1551%, healing 0/0, RF2 falling): u2 **0.071380951 mm**, RF2 **3.9014177 kN**, **82.0387%** of endpoint peak 4.7555836 kN (**{vb['final_rf2_pct_of_solver_peak']:.4f}%** of solver peak 4.8718279 kN). Complete fracture RF2<=5%: **NO**.
- Peak retained: solver increment **4.8718279 kN** at u2 0.067725638 mm cycle 3 Step2 inc6; endpoint **4.7555836 kN** at u2 0.067865326 mm cycle 3.
- Guard: c5 3 halvings then coarse-ahead-only -> enlarge level1 (rejected) -> enlarge level2 (accepted, 0 coarse ahead/0 outside/0 coarse boundary 5.764*l0, elems 16252); c6 3 halvings then accepted documented snap at 17620 elems; c7 9 halvings stop. Accepted outside damage 0; healing 0/0; no strict snap exception; documented snapshot accept c6 only.
- Elements: donor 6,954; accepted c1–c6 = 7,252, 7,757, 9,185, 10,755, 16,252, 17,620; final c6 **17,620** ({vb['elements']['final_q4']} Q4 + {vb['elements']['final_t3']} T3, {vb['elements']['final_nodes']} nodes); c7 rejected mesh 19,139.
- Cost incl rejected: PBS walltime 11077 s; continuation cycles5–7 new attempts: total **{vb['cost']['continuation_new_attempts_cycles5_7']['total_cycle_sec']} s** (pre {vb['cost']['continuation_new_attempts_cycles5_7']['preprocessing_sec']} s, solver {vb['cost']['continuation_new_attempts_cycles5_7']['solver_sec']} s, post {vb['cost']['continuation_new_attempts_cycles5_7']['postprocess_sec']} s; rejected {vb['cost']['continuation_new_attempts_cycles5_7']['rejected_total_cycle_sec']} s); recorded history totals incl inherited c1–c4: {vb['cost']['recorded_history_totals']['total_cycle_sec']} s.
- Crack path: notch tip (10,70) to final tip **({vb['crack_path']['final_tip_max_x_d_ge_0p5'][0]:.3f},{vb['crack_path']['final_tip_max_x_d_ge_0p5'][1]:.3f})**; central hole **not reached** (no central-hole arrival/re-nucleation), all 3 holes untouched; damaged components d>=0.5: {vb['crack_path']['damaged_components_d_ge_0p5']}; tip-to-central-hole-rim distance {vb['crack_path']['hole_damage']['central']['tip_to_hole_rim_mm']} mm. Minimum principal path issue: `{vb['crack_path']['note']}`

## Fixed Case 3 BAND8 1431457
- PBS `{fx['pbs']['job_id']}` `{fx['pbs']['job_name']}`: **F, Exit 0**, queue longq, walltime **45:56:14** (165374 s), cput 45:54:09, mem 7,194,420 kb, mnode003/0; STA completed.
- Peak **{fx['peak']['rf2_kN']:.6f} kN** at u2 **{fx['peak']['u2_mm']:.8f} mm**; terminal u2 **{fx['terminal']['u2_mm']:.6f} mm**, RF2 **{fx['terminal']['rf2_kN']:.10f} kN** = **{fx['terminal']['rf2_pct_of_peak']:.5f}%** of peak; **complete fracture reached (severed)**.
- Mesh: **152,876 CPE4 elements / 153,675 nodes**. Final images and full RF-u curve from (0,0) ({fx['curve_points']} points incl origin; 1183 DAT rows).
- Crack path: notch tip (10,70) -> central hole upper-left rim (~35.75,60.74, ~94°) -> traverses central hole -> re-nucleates lower-right rim (~46.3,47) -> right boundary exit **(65.0,43.9)**; separate lower-pin-hole damage cluster (57 elems d>=0.5); upper pin hole intact. Details in `C3_FIXED_1431457_FINAL_HARVEST_20261226.json`.

## Artifacts
- Variant B RF-u: `{vb_csv.name}`; fixed RF-u: `{fx_csv.name}`; overlay: `{overlay.name}`
- Variant B final images: `{vb_imgs['mesh_only'].name}`, `{vb_imgs['damage_only'].name}`
- Fixed final images: `{fx_imgs['mesh_only'].name}`, `{fx_imgs['damage_only'].name}`
- JSON reports: `C3_V21DISC6L0_FINAL_HARVEST_20261226.json`, `C3_FIXED_1431457_FINAL_HARVEST_20261226.json`
"""
 (OUT/"C3_FINAL_HARVEST_20261226.md").write_text(md,encoding="utf-8")
 # add artifact paths/hashes to json files
 for fn in ("C3_V21DISC6L0_FINAL_HARVEST_20261226.json","C3_FIXED_1431457_FINAL_HARVEST_20261226.json"):
  d=json.loads((OUT/fn).read_text())
  d["artifacts"]={k:{"path":str(v.relative_to(ROOT)).replace("\\","/"),"sha256":sha(v)} for k,v in {"overlay_png":overlay,"vb_rfu_csv":vb_csv,"fixed_rfu_csv":fx_csv,
                   "vb_mesh_only":vb_imgs["mesh_only"],"vb_damage_only":vb_imgs["damage_only"],
                   "fixed_mesh_only":fx_imgs["mesh_only"],"fixed_damage_only":fx_imgs["damage_only"],
                   "harvest_md":OUT/"C3_FINAL_HARVEST_20261226.md"}.items()}
  (OUT/fn).write_text(json.dumps(d,indent=2)+"\n",encoding="utf-8")
 print(json.dumps({"vb_peak":vb["peak_retained"],"vb_final":vb["final_rf2_kN"],"vb_status":vb["status"],"vb_crack":vb["crack_path"],
                   "fixed_peak":fx["peak"],"fixed_terminal":fx["terminal"],"fixed_path":fx["crack_path"],"overlay":str(overlay)},indent=2))

if __name__=="__main__": main()
