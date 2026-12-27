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
OUT=HERE/"c3_r4_1431590_failed_harvest_20261227"; EV=OUT/"evidence"; R3=HERE/"c3_r3_1431565_harvest_20261227/evidence"
hist=json.loads((EV/"full_history.json").read_text())["rows"]; acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
donor_obj=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(hist[0].get("cutoff_inc") or 451)
rows=[]
for fr in donor_obj["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 src=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"
 if not src.is_file(): src=R3/"attempts"/r["attempt_id"]/"rf_u_increments.csv"
 assert src.is_file(),src
 for x in sorted(csv.DictReader(src.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))):
  rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/"C3_PEAKB_R4_FINAL_RF_u_FROM_ZERO_20261227.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=curve[-1]; final=acc[-1]
fixed=list(csv.DictReader((HERE/"c3_final_harvest_20261226/C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv").open(encoding="utf-8"))); fixed_pts=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in fixed]; fixed_peak=max(fixed_pts,key=lambda p:p[1])
thesis=list(csv.DictReader((HERE/"C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv").open(encoding="utf-8"))); thesis_pts=[(float(r["u2_end_mm"]),float(r["rf2_end_kN"])) for r in thesis]; thesis_peak=max(thesis_pts,key=lambda p:p[1])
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
 fig=Figure(figsize=(15.5,10.2),dpi=110,facecolor="white"); canvas=FigureCanvasAgg(fig)
 fig.text(0.5,0.955,"Case 3 R4 1431590 — FAILED Exit1 in cycle 13 attempt 3 receiver prepare; final accepted cycle 12",ha="center",va="center",fontsize=18,fontweight="bold")
 fig.text(0.5,0.92,"u2 0.10575595 mm · RF2 1.89049 kN = 39.7531% peak 4.7555836 kN · NOT severed (target 0.23777918 kN)",ha="center",va="center",fontsize=11.5,color="#333333")
 fig.text(0.5,0.888,"47,248 elems · documented snap c12 -7.4223% · healing 0/0 · root cause c13 DONOR_H_GUARD_UNSATISFIED cap8; R5 1431621 R level headroom 8",ha="center",va="center",fontsize=11,color="#333333")
 ax=fig.add_axes([0.27,0.08,0.46,0.74]); ax.set_xlim(0,65); ax.set_ylim(0,120); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.10,antialiased=False)); ax.set_title("Final accepted mesh — mesh only",fontsize=15,pad=10); outp=OUT/"C3_R4_FINAL_cycle12_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final phase-field damage — damage only",fontsize=15,pad=10)
  cax=fig.add_axes([0.75,0.08,0.015,0.74]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/"C3_R4_FINAL_cycle12_damage_only.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
# overlay
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def axp(ax,zoom):
 ax.plot([p[0] for p in fixed_pts],[p[1] for p in fixed_pts],color="#111111",lw=1.7,label=f"Fixed Case3 BAND8 1431457 (peak {fixed_peak[1]:.6f} kN, complete fracture)")
 ax.plot([p[0] for p in thesis_pts],[p[1] for p in thesis_pts],color="#1f77b4",lw=1.5,label=f"Previous thesis incremental R5 (peak {thesis_peak[1]:.6f} kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Case3 R4 1431590 (peak {peak[1]:.7f} kN, final {term[1]:.7f} kN; failed c13 prepare)")
 ax.set_xlim((0,0.13) if zoom else (0,0.36)); ax.set_ylim(0,5.1); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
a=fig.add_axes([0.07,0.55,0.90,0.36]); axp(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5)
b=fig.add_axes([0.07,0.10,0.90,0.36]); axp(b,True); b.set_title("Peak/current zoom (u2 <= 0.13 mm)",fontsize=11); b.legend(loc="upper left",fontsize=7.5)
fig.text(0.5,0.965,"Case 3 RF-u overlay from (0,0): fixed mesh, previous thesis incremental R5 and failed Case3 R4 final accepted curve",ha="center",va="center",fontsize=14,fontweight="bold"); overlay=OUT/"C3_R4_FINAL_RF_u_OVERLAY_20261227.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
# cost, guards, crack
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8"))); old=[r for r in cc if r.get("kind")=="COARSE_DONOR" or int(r.get("cycle") or 0)<=11]; new=[r for r in cc if r not in old]
def sm(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
def pack(rs): return {"rows":len(rs),"accepted":sum(1 for r in rs if r.get("accepted")=="true"),"rejected":sum(1 for r in rs if r.get("accepted")!="true"),"preprocessing_sec":sm(rs,"preprocessing_sec"),"solver_sec":sm(rs,"abaqus_solve_sec"),"postprocess_sec":sm(rs,"postprocess_sec"),"total_cycle_sec":sm(rs,"total_cycle_sec"),"rejected_total_cycle_sec":sm([r for r in rs if r.get("accepted")!="true"],"total_cycle_sec"),"rejected_solver_sec":sm([r for r in rs if r.get("accepted")!="true"],"abaqus_solve_sec")}
cont=[r for r in rej if int(r["cycle"])>11]; enl=[r for r in cont if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"]; covhalve=[r for r in cont if r.get("status")=="REJECTED_COVERAGE_GUARD" and r.get("coverage_rollback_policy") not in (None,"enlarge_path_ahead_retry")]; gate=[r for r in cont if r.get("status")=="REJECTED_GATE_BREACH"]
# exact hold via log
logmap={}
for ln in (EV/"driver.log.jsonl").read_text(encoding="utf-8",errors="replace").splitlines():
 try: j=json.loads(ln)
 except Exception: continue
 if j.get("event")=="cycle_attempt_metrics" and j.get("attempt_id"): logmap[j["attempt_id"]]=j.get("rf2_hold_end_jump_pct")
snaps=[{"cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"status":r["status"],"documented_snap":bool(r.get("documented_snap_accept") or r.get("status")=="ACCEPTED_DOCUMENTED_SNAP"),"hold_end_jump_pct_exact":logmap.get(r["attempt_id"],r.get("rf2_hold_end_jump_pct"))} for r in acc if r.get("snap_exception_applied") or r.get("documented_snap_accept") or r.get("status") in ("ACCEPTED_SNAP_EXCEPTION","ACCEPTED_DOCUMENTED_SNAP")]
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
holes={"central":(36.5,51.0,10.0),"upper":(20.0,100.0,5.0),"lower":(20.0,20.0,5.0)}; hd={}
for name,(cx,cy,r) in holes.items():
 near=[(n,nodes[n],hi[n],math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)-r) for n in hi if math.hypot(nodes[n][0]-cx,nodes[n][1]-cy)<=r+1.5]
 hd[name]={"damaged_nodes_within_1p5mm_rim":len(near),"min_rim_dist_mm":round(min([x[3] for x in near]),4) if near else None,"tip_to_rim_mm":round(math.hypot(tip[0]-cx,tip[1]-cy)-r,3) if tip else None}
crack={"damaged_elems_d_ge_0p5":len(good),"components":len(comps),"tip_max_x":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"hole_stats":hd,"central_hole_arrival":hd["central"]["damaged_nodes_within_1p5mm_rim"]>0,"re_nucleation":None,"right_edge_exit_y":None,"lower_small_hole_damage":hd["lower"],"upper_small_hole_damage":hd["upper"]}
crack["path_summary"]="Notch tip (10,70) -> final accepted c12 crack tip "+str(crack["tip_max_x"])+"; central hole NOT yet reached (0 d>=0.5 rim nodes; tip rim distance "+str(hd['central']['tip_to_rim_mm'])+" mm); no re-nucleation/right exit; lower/upper small holes 0 rim nodes."
metrics={"schema":"C3_R4_1431590_FAILED_HARVEST_V1","date":"2026-12-27","case_id":"case3","pbs":{"job_id":"1431590.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R4","queue":"longq","state":"F","exit_status":1,"walltime":"05:44:59","walltime_sec":20699,"cput":"05:41:43","cput_sec":20503,"exec_host":"mnode005/1"},
 "failure":{"stage":"cycle 13 attempt 3 (cycle13_att03_h0_r4) prepare_cycle_attempt -> build_red_green_receiver; coverage_enlarge_level2, before Abaqus solve","root_cause":"DONOR_H_GUARD_UNSATISFIED receiver band h_max=0.145878766 > allowed 0.1425 after iterations_used=8 cap=8 post_repair_passes=0 required=4; late red-green-created T3 eid48129 at (35.642,63.412) needed one more refinement iteration; cap exhausted.","exception":"RuntimeError: DONOR_H_GUARD_UNSATISFIED: receiver band h_max=0.14587876632674496 > allowed 0.1425 (iterations_used=8, required=4, cap=8, post_repair_passes=0)","checkpoint_valid":True,"checkpoint_last_accepted_cycle":12},
 "last_accepted":{"cycle":12,"attempt_id":"cycle12_att05_h1_r4","status":"ACCEPTED_DOCUMENTED_SNAP","u2_mm":0.10575595,"rf2_kN":1.89049,"pct_peak":39.7531},
 "peak":{"solver_increment_rf2_kN":peak[1],"solver_u2_mm":peak[0],"gate_endpoint_peak_rf2_kN":4.7555836,"fixed_peak_rf2_kN":fixed_peak[1],"fixed_peak_u2_mm":fixed_peak[0],"delta_solver_vs_fixed_kN":peak[1]-fixed_peak[1],"delta_solver_vs_fixed_pct":100*(peak[1]-fixed_peak[1])/fixed_peak[1],"delta_endpoint_vs_fixed_kN":4.7555836-fixed_peak[1],"previous_thesis_peak_rf2_kN":thesis_peak[1]},
 "final":{"u2_mm":term[0],"rf2_kN":term[1],"pct_of_gate_peak":100*term[1]/4.7555836,"pct_of_solver_peak":100*term[1]/peak[1],"severance_threshold_kN":0.23777918,"severed":term[1]<=0.23777918},
 "guard":{"continuation_rejected_attempts":len(cont),"history_rejected_attempts":len(rej)-len(cont),"total_rejected":len(rej),"coverage_enlarge_events":len(enl),"coverage_enlarge_levels_resulting":[int(r.get("coverage_enlarge_level") or 0)+1 for r in enl],"coverage_halve_events":len(covhalve),"gate_breach_halves":len(gate),"c13_crash_attempt":"cycle13_att03_h0_r4","snap_events":snaps},
 "healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},
 "elements":{"donor":int(hist[0].get("elems") or 0),"final_accepted":int(final["elems"]),"final_q4":len(snap["quads"]),"final_t3":len(snap["tris"]),"final_nodes":len(snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in acc),"max_rejected":max(int(r["elems"]) for r in rej if r.get("elems"))},
 "cost":{"history_through_cycle_11":pack(old),"continuation_after_cycle_11":pack(new),"recorded_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},
 "rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rows),"peak":list(peak),"terminal":list(term)},
 "crack_path":crack,"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},
 "corrected_submission":{"pbs_job_id":"1431621.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R5","state":"R","resume_from_cycle":12,"retained_peak_rf2_kN":4.7555836,"receiver_allowed_max_level":8,"receiver_max_refinement_iterations":8,"datacheck":"PASS_BOTH"}}
(OUT/"C3_R4_FAILED_HARVEST_20261227.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"peak":peak,"final":term,"guard":metrics["guard"],"cost":metrics["cost"],"elements":metrics["elements"],"crack":crack},indent=2)[:4000])
