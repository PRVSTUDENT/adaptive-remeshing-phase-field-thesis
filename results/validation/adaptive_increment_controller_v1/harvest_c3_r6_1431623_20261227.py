import csv,gzip,json,math,sys
from pathlib import Path
from collections import defaultdict
import numpy as np, matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
OUT=HERE/"c3_r6_1431623_harvest_20261227"; EV=OUT/"evidence"
summ=json.loads((EV/"run_summary.json").read_text()); hist=json.loads((EV/"full_history.json").read_text())["rows"]
acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
donor_obj=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(hist[0].get("cutoff_inc") or 452)
rows=[]
for fr in donor_obj["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 p=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))):
  rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/"C3_PEAKB_R6_FINAL_RF_u_FROM_ZERO_20261227.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=curve[-1]; final=acc[-1]
fx=list(csv.DictReader((HERE/"c3_final_harvest_20261226/C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv").open(encoding="utf-8"))); fixed_pts=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in fx]; fixed_peak=max(fixed_pts,key=lambda p:p[1])
th=list(csv.DictReader((HERE/"C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv").open(encoding="utf-8"))); thesis_pts=[(float(r["u2_end_mm"]),float(r["rf2_end_kN"])) for r in th]; thesis_peak=max(thesis_pts,key=lambda p:p[1])
snap=json.loads((EV/"attempts"/final["attempt_id"]/"mesh_damage_snapshot.json").read_text())
nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; de={int(x[0]):float(x[1]) for x in snap["d_elem"]}
polys=[];dvals=[];edges=set()
for q in snap["quads"]:
 ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
 for k in range(4): a,b=ids[k],ids[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
for t in snap["tris"]:
 ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
 for k in range(3): a,b=ids[k],ids[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
dvals=np.asarray(dvals,float); imgs={}
for kind in ("mesh_only","damage_only"):
 fig=Figure(figsize=(14.5,10.5),dpi=110,facecolor="white"); canvas=FigureCanvasAgg(fig)
 fig.text(0.5,0.95,"Case 3 R6 1431623 — STOPPED_COVERAGE_GUARD_LIMIT final accepted cycle 16",ha="center",va="center",fontsize=20,fontweight="bold")
 fig.text(0.5,0.91,"u2 0.15575595 mm · RF2 1.670192 kN = 35.1207% peak 4.7555836 kN · NOT severed (target 0.23777918 kN)",ha="center",va="center",fontsize=12,color="#333333")
 fig.text(0.5,0.875,"50,954 elems · no snap R6 · healing 0/0 · c17 max halvings8 on right-rim re-nucleation nodes d0.1502-0.1576; R7 1431692 R",ha="center",va="center",fontsize=12,color="#333333")
 ax=fig.add_axes([0.26,0.09,0.48,0.70]); ax.set_xlim(0,65); ax.set_ylim(0,120); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.08,antialiased=False)); ax.set_title("Final accepted mesh — mesh only",fontsize=16,pad=10); outp=OUT/"C3_R6_FINAL_cycle16_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final phase-field damage — damage only",fontsize=16,pad=10)
  cax=fig.add_axes([0.77,0.09,0.015,0.70]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/"C3_R6_FINAL_cycle16_damage_only.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def axp(ax,zoom):
 ax.plot([p[0] for p in fixed_pts],[p[1] for p in fixed_pts],color="#111111",lw=1.7,label=f"Fixed Case3 BAND8 1431457 (peak {fixed_peak[1]:.6f} kN, complete fracture)")
 ax.plot([p[0] for p in thesis_pts],[p[1] for p in thesis_pts],color="#1f77b4",lw=1.5,label=f"Previous thesis incremental R5 (peak {thesis_peak[1]:.6f} kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Improved Case 3 R6 1431623 (solver peak {peak[1]:.8f} kN, stop {term[1]:.8f} kN)")
 ax.set_xlim((0,0.205) if zoom else (0,0.24)); ax.set_ylim(0,5.4); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
a=fig.add_axes([0.07,0.55,0.90,0.36]); axp(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5)
b=fig.add_axes([0.07,0.10,0.90,0.36]); axp(b,True); b.set_title("Peak/post-peak zoom (u2 <= 0.205 mm)",fontsize=11); b.legend(loc="lower left",fontsize=7.5)
fig.text(0.5,0.965,"Case 3 R6 1431623 RF-u overlay from (0,0): fixed, previous thesis incremental and improved Case 3 R6",ha="center",va="center",fontsize=14,fontweight="bold"); overlay=OUT/"C3_R6_FINAL_RF_u_OVERLAY_20261227.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
def sm(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
rejl=[r for r in cc if r.get("accepted")!="true" and r.get("kind")=="CYCLE_ATTEMPT"]
# crack path + holes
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
cm=[{"size":len(c),"x_min":round(min(cen(conn[e])[0] for e in c),2),"x_max":round(max(cen(conn[e])[0] for e in c),2),"y_min":round(min(cen(conn[e])[1] for e in c),2),"y_max":round(max(cen(conn[e])[1] for e in c),2)} for c in comps[:6]]
hi={n:d for n,d in dn.items() if d>=0.5}; tip=max([(nodes[n][0],nodes[n][1],hi[n]) for n in hi],key=lambda x:x[0]) if hi else None
holes={"central":(36.5,51.0,10.0),"upper":(20.0,100.0,5.0),"lower":(20.0,20.0,5.0)}
def hstats(cx,cy,hr,margin=1.5):
 vals=[(n,d,math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)-hr) for n,d in dn.items() if math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)<=hr+margin]
 d05=[v for v in vals if v[1]>=0.5]; d15=[v for v in vals if v[1]>=0.15]
 near=[v for v in vals if v[2]>=0]
 return {"rim_margin_mm":margin,"damaged_rim_nodes_d_ge_0p5":len(d05),"max_d_within_margin":round(max((v[1] for v in vals),default=0.0),4),"damaged_nodes_d_ge_0p15_within_margin":len(d15),"min_rim_distance_d_ge_0p5_mm":round(min((v[2] for v in d05),default=None),4) if d05 else None,"min_rim_distance_all_rim_nodes_mm":round(min((v[2] for v in near),default=0.0),4) if near else None}
hd={k:hstats(*v) for k,v in holes.items()}
# right-side re-nucleation/exit stats
right_rim=[(n,d,math.hypot(nodes[n][0]-36.5,nodes[n][1]-51)-10) for n,d in dn.items() if nodes[n][0]>37.5 and abs(nodes[n][1]-51)<=15 and math.hypot(nodes[n][0]-36.5,nodes[n][1]-51)<=11.5]
exit_nodes=[(n,d,nodes[n][1]) for n,d in dn.items() if nodes[n][0]>=64.9 and d>=0.5]
crack={"damaged_elems_d_ge_0p5":len(good),"components":len(comps),"largest_components":cm,"tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"hole_stats":hd,"central_hole_arrival":hd["central"]["damaged_rim_nodes_d_ge_0p5"]>0,"central_hole_max_d_within_1p5mm":hd["central"]["max_d_within_margin"],"max_d_right_rim_region_x_gt_37p5":round(max((d for n,d,r in right_rim),default=0.0),4),"max_d_right_rim_region_x_gt_37p5_total_hole_right":round(max((d for n,d in dn.items() if nodes[n][0]>46.0 and 40<=nodes[n][1]<=62),default=0.0),4),"re_nucleation_point":None,"right_edge_exit_y_mm":round(exit_nodes[0][2],3) if exit_nodes else None,"lower_small_hole_damage":hd["lower"],"upper_small_hole_damage":hd["upper"],
 "path_summary":f"Adaptive R6: notch tip (10,70) -> max-x d>=0.5 tip {tuple(round(x,3) for x in tip[:2]) if tip else None}; main d>=0.5 component x{cm[0]['x_min']}-{cm[0]['x_max']}, y{cm[0]['y_min']}-{cm[0]['y_max']}. Central-hole arrival {hd['central']['damaged_rim_nodes_d_ge_0p5']>0} (max d within 1.5mm rim {hd['central']['max_d_within_margin']}); right-side re-nucleation subthreshold d~0.15-0.158 just outside 0.5mm hole clearance, no d>=0.5 re-nucleation point; no right-edge exit (exit nodes {len(exit_nodes)}). Lower small hole d>=0.5 rim nodes {hd['lower']['damaged_rim_nodes_d_ge_0p5']} maxd {hd['lower']['max_d_within_margin']}; upper small hole {hd['upper']['damaged_rim_nodes_d_ge_0p5']} maxd {hd['upper']['max_d_within_margin']}. NOT severed at RF2 {term[1]:.8f} kN={100*term[1]/4.7555836:.4f}% peak. Fixed BAND8: central arrival upper-left rim (35.75,60.74), re-nucleation lower-right rim (46.3,47), right-edge exit y~43.9, lower small hole damage 57 elems/83 rim nodes, upper intact."}
metrics={"schema":"C3_R6_1431623_HARVEST_V1","date":"2026-12-27","case_id":"case3","pbs":{"job_id":"1431623.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R6","queue":"longq","state":"F","exit_status":0,"walltime":"08:24:55","walltime_sec":30295,"reported_elapsed_sec":30293,"cput":"08:19:58","cput_sec":29998,"mem_kb":39381104,"exec_host":"mnode005/1"},
 "status":summ["status"],"termination_reason":summ["termination_reason"],"severed":False,"complete_fracture_reached":False,"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"last_accepted_status":final["status"],
 "peak":{"solver_increment_rf2_kN":peak[1],"solver_u2_mm":peak[0],"retained_gate_peak_rf2_kN":4.7555836,"retained_peak_u2_mm":0.067865326,"fixed_peak_rf2_kN":fixed_peak[1],"fixed_peak_u2_mm":fixed_peak[0],"delta_solver_vs_fixed_kN":peak[1]-fixed_peak[1],"delta_solver_vs_fixed_pct":100*(peak[1]-fixed_peak[1])/fixed_peak[1],"delta_retained_vs_fixed_kN":4.7555836-fixed_peak[1],"previous_thesis_peak_rf2_kN":thesis_peak[1]},
 "final":{"u2_mm":term[0],"rf2_kN":term[1],"pct_of_gate_peak":100*term[1]/4.7555836,"pct_of_solver_peak":100*term[1]/peak[1],"severance_threshold_kN":0.23777918,"severed":term[1]<=0.23777918},
 "guard":{"total_rejected":len(rej),"coverage_enlarge_events":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),"coverage_halve_events":sum(1 for r in rej if r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),"gate_breach_halves":sum(1 for r in rej if r.get("status")=="REJECTED_GATE_BREACH"),"cycle17_stop":"COVERAGE_GUARD_MAX_HALVINGS_8 at h8 on 4-6 right-side central-hole re-nucleation nodes x~46-47,y~50-52 d0.1502-0.1576 just outside 0.5mm hole clearance; far from current tip band but active secondary zone","snap_events":[{"cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"status":r.get("status"),"rf2_hold_end_jump_pct":r.get("rf2_hold_end_jump_pct")} for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("snap_exception_applied")]},
 "healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},
 "elements":{"donor":int(hist[0].get("elems") or 0),"final_accepted":int(final["elems"]),"final_q4":len(snap["quads"]),"final_t3":len(snap["tris"]),"final_nodes":len(snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in acc),"max_rejected":max(int(r["elems"]) for r in rej if r.get("elems"))},
 "cost":{"total_rows":len(cc),"solver_sec":sm(cc,"abaqus_solve_sec"),"preprocessing_sec":sm(cc,"preprocessing_sec"),"postprocess_sec":sm(cc,"postprocess_sec"),"total_cycle_sec":sm(cc,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rejl,"total_cycle_sec"),"rejected_solver_sec":sm(rejl,"abaqus_solve_sec"),"recorded_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},
 "rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rows),"peak":list(peak),"terminal":list(term)},
 "crack_path":crack,"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},
 "corrected_submission":{"pbs_job_id":"1431692.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R7","state":"R","resume_from_cycle":16,"retained_peak_rf2_kN":4.7555836,"band_include_damage_threshold":0.15,"hole_clearance_mm":0.5,"datacheck":"PASS_BOTH"}}
(OUT/"C3_R6_HARVEST_20261227.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"peak":peak,"final":term,"guard":metrics["guard"],"elements":metrics["elements"],"cost_short":{k:metrics["cost"][k] for k in ("total_cycle_sec","rejected_total_cycle_sec","solver_sec","rejected_solver_sec")},"crack":crack},indent=2)[:5000])
