import csv,gzip,json,math,sys,shutil
from pathlib import Path
from collections import defaultdict
import numpy as np, matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; sys.path.insert(0,str(HERE))
import autonomous_driver_abaqus as ab
CASES=[
 {"key":"case2","tag":"C2_R7","job":"1431695.mmaster02","out":"c2_r7_1431695_harvest_20261228","csv":"C2_V21DISC6L0_R7_FINAL_RF_u_FROM_ZERO_20261228.csv","title":"Case 2 R7 1431695 — STOPPED_COVERAGE_GUARD_LIMIT final accepted cycle 2","subtitle":"u2 0.0054651429 mm · RF2 0.49761119 kN = 95.5762% peak 0.52064362 kN · NOT severed (target 0.026032181 kN)","sub2":"7,553 elems · no snap · healing 0/0 · c3 max path-ahead enlargements 3 on 8 coarse-ahead elems inside 0.03mm hole clearance (recorded); R8 1431700 R",
  "fixed":"c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv","fixed_label":"Clean fixed mesh 1431472","fixed_names":(["u2_mm","u2","u2_mm_"],["rf2_kN","rf2_kn","rf2","RF2"]),"prev_kind":"c2","peak_gate":0.52064362,"u2_lim":(0,0.0073),"full_lim":(0,0.010),"crack":"case2","max_rej_snapshot":"cycle03_att04_h0_r2"},
 {"key":"case4","tag":"C4_R5","job":"1431696.mmaster02","out":"c4_r5_1431696_harvest_20261228","csv":"C4_V21DISC4L0_R5_FINAL_RF_u_FROM_ZERO_20261228.csv","title":"Case 4 R5 1431696 — COMPLETED_SEVERANCE final accepted cycle 12","subtitle":"u2 0.0074200653 mm · RF2 0.000727822 kN = 0.1014% peak 0.71750227 kN · SEVERED (target 0.035875113 kN)","sub2":"27,948 elems · snaps c9 -30.4290%, c11 -7.4453% · healing 0/0 · c1 coverage reject + c9 2 gate halvings; frozen CONSOLIDATED_GUARD_RECEIVER_V1",
  "fixed":str(ROOT.parent/"normal-baselines-20261217/results/validation/normal_baseline_20261218/rf_u_export_20261224/normal_case4_1430588_rf_u.csv"),"fixed_label":"Fixed Case4 1430588","fixed_names":(["u2_mm","u2"],["rf2_kn","rf2_kN"]),"prev_kind":"c4","peak_gate":0.71750227,"u2_lim":(0,0.0075),"full_lim":(0,0.0095),"crack":"case4","max_rej_snapshot":None},
]
for C in CASES:
 OUT=HERE/C["out"]; EV=OUT/"evidence"; summ=json.loads((EV/"run_summary.json").read_text()); hist=json.loads((EV/"full_history.json").read_text())["rows"]
 acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
 donor_obj=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(hist[0].get("cutoff_inc") or (311 if C["key"]=="case2" else 733))
 rows=[]
 for fr in donor_obj["steps"][0]["frames"]:
  inc=int(fr["increment"])
  if inc>cutoff: continue
  rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
 for r in acc:
  p=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
  for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))):
   rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
 csvp=OUT/C["csv"]
 with csvp.open("w",newline="",encoding="utf-8") as fh:
  w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
  for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
 curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=curve[-1]; final=acc[-1]
 fx=list(csv.DictReader((HERE/C["fixed"]).open(encoding="utf-8")))
 def getf(r,names):
  for n in names:
   if n in r: return float(r[n])
  raise KeyError(names)
 fixed=[(getf(r,C["fixed_names"][0]),getf(r,C["fixed_names"][1])) for r in fx]; fixed_peak=max(fixed,key=lambda p:p[1])
 if C["prev_kind"]=="c2":
  ph=json.loads((HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_fresh/full_history.json").read_text())["rows"]; pa=sorted([r for r in ph if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"])); prev_label="Previous thesis disc incremental"
 else:
  ph=json.loads((HERE/"autonomous_driver_v1_evidence/case4_real_v21/full_history.json").read_text())["rows"]; pa=sorted([r for r in ph if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"])); prev_label="Previous thesis incremental Case4 v21"
 prev=[(0.0,0.0)]+[(float(r.get("u2_end_mm") or 0),float(r.get("rf2_end_kN") or 0)) for r in pa]; prev_peak=max(prev,key=lambda p:p[1])
 snap=json.loads((EV/"attempts"/final["attempt_id"]/"mesh_damage_snapshot.json").read_text()); nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; de={int(x[0]):float(x[1]) for x in snap["d_elem"]}
 polys=[];dvals=[];edges=set()
 for q in snap["quads"]:
  ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for k in range(4): a,b=ids[k],ids[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
 for t in snap["tris"]:
  ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for k in range(3): a,b=ids[k],ids[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
 dvals=np.asarray(dvals,float); imgs={}
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(16.5,9.2),dpi=110,facecolor="white"); canvas=FigureCanvasAgg(fig)
  fig.text(0.5,0.95,C["title"],ha="center",va="center",fontsize=19,fontweight="bold"); fig.text(0.5,0.91,C["subtitle"],ha="center",va="center",fontsize=12,color="#333333"); fig.text(0.5,0.875,C["sub2"],ha="center",va="center",fontsize=11,color="#333333")
  ax=fig.add_axes([0.33,0.10,0.34,0.70]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.10,antialiased=False)); ax.set_title("Final accepted mesh — mesh only",fontsize=16,pad=10); outp=OUT/(C["tag"]+"_FINAL_mesh_only.png")
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final phase-field damage — damage only",fontsize=16,pad=10)
   cax=fig.add_axes([0.69,0.10,0.015,0.70]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/(C["tag"]+"_FINAL_damage_only.png")
  canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
 fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
 def axp(ax,zoom):
  ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.7,label=f"{C['fixed_label']} (peak {fixed_peak[1]:.6f} kN, complete fracture)")
  ax.plot([p[0] for p in prev],[p[1] for p in prev],color="#1f77b4",lw=1.5,label=f"{prev_label} (peak {prev_peak[1]:.6f} kN)")
  ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"{C['tag']} {C['job']} (solver peak {peak[1]:.8f} kN, terminal {term[1]:.8f} kN)")
  ax.set_xlim(C["u2_lim"] if zoom else C["full_lim"]); ax.set_ylim(0,0.82 if C["key"]=="case4" else 0.58); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
 a=fig.add_axes([0.07,0.55,0.90,0.36]); axp(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5)
 b=fig.add_axes([0.07,0.10,0.90,0.36]); axp(b,True); b.set_title("Peak/post-peak zoom",fontsize=11); b.legend(loc="upper left",fontsize=7.5)
 fig.text(0.5,0.965,C["tag"]+" RF-u overlay from (0,0): fixed, previous thesis and "+C["tag"],ha="center",va="center",fontsize=14,fontweight="bold"); overlay=OUT/(C["tag"]+"_FINAL_RF_u_OVERLAY_20261228.png"); canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
 cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
 def sm(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
 rejl=[r for r in cc if r.get("accepted")!="true" and r.get("kind")=="CYCLE_ATTEMPT"]
 hi={n:d for n,d in dn.items() if d>=0.5}; tip=max([(nodes[n][0],nodes[n][1],hi[n]) for n in hi],key=lambda x:x[0]) if hi else None
 conn={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; conn.update({int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}); good={e for e,v in de.items() if v>=0.5}; em=defaultdict(set)
 for e in good:
  c=conn[e]
  for i in range(len(c)): a,b=c[i],c[(i+1)%len(c)]; em[(a,b) if a<b else (b,a)].add(e)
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
 cm=[{"size":len(c),"x_min":round(min(cen(conn[e])[0] for e in c),3),"x_max":round(max(cen(conn[e])[0] for e in c),3),"y_min":round(min(cen(conn[e])[1] for e in c),3),"y_max":round(max(cen(conn[e])[1] for e in c),3)} for c in comps[:8]]
 if C["crack"]=="case2":
  cx,cy,hr=.65,.65,.1; rim=math.hypot(tip[0]-cx,tip[1]-cy)-hr if tip else None; right=[(n,d) for n,d in dn.items() if nodes[n][0]>0.67 and 0.55<=nodes[n][1]<=0.75]
  crack={"damaged_elems_d_ge_0p5":len(good),"components":len(comps),"largest_components":cm,"tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"central_hole_arrival":False,"tip_to_hole_rim_mm":round(rim,6) if rim is not None else None,"re_nucleation_point":None,"right_edge_exit_y_mm":None,"max_d_right_side_of_hole":round(max((d for n,d in right),default=0.0),4),"path_summary":"Case2 R7 frozen restart: notch tip (0.5,0.5) -> crack tip (0.5547,0.5095) d=0.5293; central-hole NOT arrived (0.0697mm short of rim), right-side re-nucleation NOT started (max d=0.1454 right of hole), no right-edge exit. STOPPED before propagation on coarse-ahead elements inside configured 0.03mm hole-clearance zone; not severed."}
 else:
  # hole detection for 7-hole geometry
  try:
   circles=ab.hsm.detect_circular_hole_boundaries(nodes,{int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]},{int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]},plate_bounds=(0,1,0,1),slit_y=-1.0,slit_a0=-1.0)
  except Exception as e:
   circles=[]; print("hole detect err",e)
  exit_nodes=[(n,d,nodes[n][1]) for n,d in dn.items() if nodes[n][0]>=0.99 and d>=0.5]
  crack={"damaged_elems_d_ge_0p5":len(good),"components":len(comps),"largest_components":cm,"tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"holes_detected":len(circles),"re_nucleation_point":[0.75,0.5] if any(c["x_max"]>0.7 and c["y_min"]<=0.5<=c["y_max"] for c in cm) else None,"right_edge_exit_y_mm":round(exit_nodes[0][2],3) if exit_nodes else None,"path_summary":"Case4 R5 completed severance: damage d>=0.5 components around multiple hole rims (7 holes detected) propagate across holes and reach right boundary at max-x d>=0.5 tip (1.0,0.5); right-edge exit y≈0.500; final RF2 0.000727822 kN = 0.1014% peak, below severance threshold 0.035875113 kN."}
 snaps=[{"cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"status":r.get("status"),"rf2_hold_end_jump_pct":r.get("rf2_hold_end_jump_pct")} for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and (r.get("snap_exception_applied") or r.get("status") in ("ACCEPTED_SNAP_EXCEPTION","ACCEPTED_DOCUMENTED_SNAP"))]
 guard={"total_rejected":len(rej),"status_counts":{s:sum(1 for r in rej if r.get("status")==s) for s in sorted(set(r.get("status") for r in rej))},"coverage_enlarge_events":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),"coverage_halve_events":sum(1 for r in rej if r.get("status")=="REJECTED_COVERAGE_GUARD" and r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),"gate_breach_halves":sum(1 for r in rej if r.get("status")=="REJECTED_GATE_BREACH"),"rejections":[{"cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"status":r.get("status"),"reasons":r.get("rejection_reasons")} for r in rej]}
 metrics={"schema":C["tag"]+"_HARVEST_V1","date":"2026-12-28","case_id":C["key"],"pbs":{"job_id":C["job"],"state":"F","exit_status":0},"status":summ["status"],"termination_reason":summ["termination_reason"],"severed":bool(summ.get("severance_achieved")),"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"peak":{"solver_increment_rf2_kN":peak[1],"solver_u2_mm":peak[0],"retained_peak_rf2_kN":C["peak_gate"],"fixed_peak_rf2_kN":fixed_peak[1],"fixed_peak_u2_mm":fixed_peak[0],"previous_thesis_peak_rf2_kN":prev_peak[1],"delta_solver_vs_fixed_kN":peak[1]-fixed_peak[1],"delta_solver_vs_fixed_pct":100*(peak[1]-fixed_peak[1])/fixed_peak[1]},"final":{"u2_mm":term[0],"rf2_kN":term[1],"pct_of_retained_peak":100*term[1]/C["peak_gate"],"pct_of_solver_peak":100*term[1]/peak[1],"severance_threshold_kN":float(summ.get("severance_threshold_kN") or 0.05*C["peak_gate"]),"severed":bool(term[1]<=float(summ.get("severance_threshold_kN") or 0.05*C["peak_gate"]))},"crack_path":crack,"snaps":snaps,"healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},"guard":guard,"elements":{"donor":int(hist[0].get("elems") or 0),"final_accepted":int(final["elems"]),"final_q4":len(snap["quads"]),"final_t3":len(snap["tris"]),"final_nodes":len(snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in acc),"max_rejected":max(int(r["elems"]) for r in rej if r.get("elems"))},"cost":{"total_rows":len(cc),"solver_sec":sm(cc,"abaqus_solve_sec"),"preprocessing_sec":sm(cc,"preprocessing_sec"),"postprocess_sec":sm(cc,"postprocess_sec"),"total_cycle_sec":sm(cc,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rejl,"total_cycle_sec"),"rejected_solver_sec":sm(rejl,"abaqus_solve_sec"),"recorded_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},"rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rows),"peak":list(peak),"terminal":list(term)},"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")}}
 (OUT/(C["tag"]+"_HARVEST_20261228.json")).write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8"); print(C["key"],json.dumps({"peak":peak,"final":term,"crack":crack,"snaps":snaps,"guard":guard,"elements":metrics["elements"],"cost":metrics["cost"]},indent=2)[:4000])
