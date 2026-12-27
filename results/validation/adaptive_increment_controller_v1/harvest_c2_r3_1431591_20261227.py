import csv,gzip,hashlib,json,math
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
OUT=HERE/"c2_r3_1431591_harvest_20261227"; EV=OUT/"evidence"; R2=HERE/"c2_r2_1431575_harvest_20261227/evidence"
summ=json.loads((EV/"run_summary.json").read_text()); hist=json.loads((EV/"full_history.json").read_text())["rows"]
acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
donor_obj=json.load(gzip.open(R2/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(hist[0].get("cutoff_inc") or 311)
rows=[]
for fr in donor_obj["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 src=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"
 if not src.is_file(): src=R2/"attempts"/r["attempt_id"]/"rf_u_increments.csv"
 assert src.is_file(),src
 for x in sorted(csv.DictReader(src.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))):
  rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/"C2_V21DISC6L0_R3_FINAL_RF_u_FROM_ZERO_20261227.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=curve[-1]; final=acc[-1]
# clean fixed 1431472 curve
fx=list(csv.DictReader((EV/"clean_fixed_1431472_rf_u.csv").open(encoding="utf-8"))); fk=list(fx[0].keys()); print("fixed cols",fk)
def getf(r,names):
 for n in names:
  if n in r: return float(r[n])
 raise KeyError(names)
fixed=[(getf(r,["u2_mm","u2","u2_mm_"]),getf(r,["rf2_kN","rf2_kn","rf2","RF2"])) for r in fx]; fixed_peak=max(fixed,key=lambda p:p[1])
fresh_hist=json.loads((HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_fresh/full_history.json").read_text())["rows"]; fresh_acc=sorted([r for r in fresh_hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"]))
fresh=[(0.0,0.0)]+[(float(r.get("u2_end_mm") or 0),float(r.get("rf2_end_kN") or 0)) for r in fresh_acc]; fresh_peak=max(fresh,key=lambda p:p[1])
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
 fig=Figure(figsize=(16.5,9.2),dpi=110,facecolor="white"); canvas=FigureCanvasAgg(fig)
 fig.text(0.5,0.95,"Case 2 R3 1431591 — STOPPED_COVERAGE_GUARD_LIMIT final accepted cycle 11",ha="center",va="center",fontsize=21,fontweight="bold")
 fig.text(0.5,0.91,"u2 0.006468268 mm · RF2 0.44027161 kN = 84.5639% peak · NOT severed (target 0.0260319 kN)",ha="center",va="center",fontsize=12,color="#333333")
 fig.text(0.5,0.875,"9,279 elems · no snap accepted · healing 0/0 · c12 stopped max coverage halvings 10 (node 3057 rim dist 0.0231 mm); R4 1431619 R",ha="center",va="center",fontsize=12,color="#333333")
 ax=fig.add_axes([0.33,0.10,0.34,0.70]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.12,antialiased=False)); ax.set_title("Final accepted mesh — mesh only",fontsize=16,pad=10); outp=OUT/"C2_R3_FINAL_cycle11_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final phase-field damage — damage only",fontsize=16,pad=10)
  cax=fig.add_axes([0.69,0.10,0.015,0.70]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/"C2_R3_FINAL_cycle11_damage_only.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
# overlay ONLY 3 curves
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def axp(ax,zoom):
 ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.7,label="Clean fixed mesh 1431472 (peak 0.54471624 kN, complete fracture)")
 ax.plot([p[0] for p in fresh],[p[1] for p in fresh],color="#1f77b4",lw=1.5,label="Previous thesis disc incremental (peak 0.54208164 kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Improved Case 2 R3 1431591 (solver peak {peak[1]:.8f} kN, stop {term[1]:.8f} kN)")
 ax.set_xlim((0,0.0063) if zoom else (0,0.010)); ax.set_ylim(0,0.58); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
a=fig.add_axes([0.07,0.55,0.90,0.36]); axp(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5)
b=fig.add_axes([0.07,0.10,0.90,0.36]); axp(b,True); b.set_title("Peak zoom (u2 <= 0.0063 mm)",fontsize=11); b.legend(loc="upper left",fontsize=7.5)
fig.text(0.5,0.965,"Case 2 R3 1431591 RF-u overlay from (0,0): clean fixed 1431472, previous thesis disc incremental, improved adaptive",ha="center",va="center",fontsize=14,fontweight="bold"); overlay=OUT/"C2_R3_FINAL_RF_u_OVERLAY_20261227.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
# cost/guards
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8"))); old=[r for r in cc if r.get("kind")=="COARSE_DONOR" or int(r.get("cycle") or 0)<=6]; new=[r for r in cc if r not in old]
def sm(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
def pack(rs): return {"rows":len(rs),"accepted":sum(1 for r in rs if r.get("accepted")=="true"),"rejected":sum(1 for r in rs if r.get("accepted")!="true"),"preprocessing_sec":sm(rs,"preprocessing_sec"),"solver_sec":sm(rs,"abaqus_solve_sec"),"postprocess_sec":sm(rs,"postprocess_sec"),"total_cycle_sec":sm(rs,"total_cycle_sec"),"rejected_total_cycle_sec":sm([r for r in rs if r.get("accepted")!="true"],"total_cycle_sec"),"rejected_solver_sec":sm([r for r in rs if r.get("accepted")!="true"],"abaqus_solve_sec")}
cont=[r for r in rej if int(r["cycle"])>6]; halve=[r for r in cont if r.get("status")=="REJECTED_COVERAGE_GUARD"]; enl=[r for r in cont if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"]; gate=[r for r in cont if r.get("status")=="REJECTED_GATE_BREACH"]
snaps=[{"cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"status":r["status"],"hold_end_jump_pct":r.get("rf2_hold_end_jump_pct")} for r in acc if r.get("snap_exception_applied") or r.get("documented_snap_accept")]
# crack path
conn={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; conn.update({int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}); good={e for e,v in de.items() if v>=0.5}
em=defaultdict(set)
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
hi={n:d for n,d in dn.items() if d>=0.5}; tip=max([(nodes[n][0],nodes[n][1],hi[n]) for n in hi],key=lambda x:x[0]) if hi else None
cx,cy,r=0.65,0.65,0.1; near=[(n,nodes[n],hi[n],math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)-r) for n in hi if math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)<=r+1.5]
crack={"damaged_elems_d_ge_0p5":len(good),"components":len(comps),"tip_max_x":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"central_hole_arrival":len(near)>0,"central_hole_damaged_rim_nodes":len(near),"central_hole_min_rim_dist_mm":round(min([x[3] for x in near]),4) if near else None,"tip_to_hole_rim_mm":round(math.hypot(tip[0]-cx,tip[1]-cy)-r,4) if tip else None,"re_nucleation_point":None,"right_edge_exit_y_mm":None,"hole_untouched":bool(all(x.get("holes_untouched") for x in acc))}
crack["path_summary"]="Notch tip (0.5,0.5) -> crack tip near central-hole lower-left rim (0.6129,0.5571); hole arrival at lower-left rim; right-side re-nucleation/right-edge exit not yet achieved (right rim subthreshold d~0.197). Fixed 1431472: central-hole arrival (0.6116,0.5573), re-nucleation right rim (0.7500,0.6436), right-edge exit y~0.629-0.656."
metrics={"schema":"C2_R3_1431591_HARVEST_V1","date":"2026-12-27","case_id":"case2","pbs":{"job_id":"1431591.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R3","queue":"longq","state":"F","exit_status":0,"walltime":"04:07:47","walltime_sec":14867,"cput":"03:56:46","cput_sec":14206},
 "status":summ["status"],"termination_reason":summ["termination_reason"],"complete_fracture_reached":False,"severed":False,"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"last_accepted_status":final["status"],
 "peak":{"solver_increment_rf2_kN":peak[1],"solver_u2_mm":peak[0],"gate_peak_rf2_kN":0.52063799,"clean_fixed_1431472_peak_rf2_kN":fixed_peak[1],"clean_fixed_peak_u2_mm":fixed_peak[0],"delta_solver_vs_clean_fixed_kN":peak[1]-fixed_peak[1],"delta_solver_vs_clean_fixed_pct":100*(peak[1]-fixed_peak[1])/fixed_peak[1],"delta_gate_vs_clean_fixed_kN":0.52063799-fixed_peak[1],"previous_thesis_disc_peak_rf2_kN":fresh_peak[1]},
 "final":{"u2_mm":term[0],"rf2_kN":term[1],"pct_of_gate_peak":100*term[1]/0.52063799,"pct_of_solver_peak":100*term[1]/peak[1],"severance_threshold_kN":0.0260319,"severed":term[1]<=0.0260319},
 "guard":{"continuation_rejected_attempts":len(cont),"history_rejected_attempts":len(rej)-len(cont),"total_rejected":len(rej),"coverage_enlarge_events":len(enl),"coverage_halve_events":len(halve),"gate_breach_halves":len(gate),"cycle12_stop":"COVERAGE_GUARD_MAX_HALVINGS_10 at h10 on node3057 d=0.1500 rim distance 0.0231mm","snap_events":snaps},
 "healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},
 "elements":{"donor":int(hist[0].get("elems") or 0),"final_accepted":int(final["elems"]),"final_q4":len(snap["quads"]),"final_t3":len(snap["tris"]),"final_nodes":len(snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in acc),"max_rejected":max(int(r["elems"]) for r in rej if r.get("elems"))},
 "cost":{"history_through_cycle_6":pack(old),"continuation_after_cycle_6":pack(new),"recorded_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},
 "rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rows),"peak":list(peak),"terminal":list(term)},
 "crack_path":crack,"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},
 "corrected_submission":{"pbs_job_id":"1431619.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R4","state":"R","resume_from_cycle":11,"retained_peak_rf2_kN":0.52063799,"hole_clearance_mm":0.03,"datacheck":"PASS_BOTH"}}
(OUT/"C2_R3_HARVEST_20261227.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"peak":peak,"final":term,"guard":metrics["guard"],"cost":metrics["cost"],"elements":metrics["elements"],"crack":crack},indent=2)[:3500])
