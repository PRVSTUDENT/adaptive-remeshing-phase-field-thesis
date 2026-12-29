import csv,gzip,json,math
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; OUT=HERE/"c3_r10_1431899_harvest_20261229"; EV=OUT/"evidence"
summ=json.loads((EV/"run_summary.json").read_text()); hist=json.loads((EV/"full_history.json").read_text())["rows"]; acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]; final=acc[-1]
donor=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(next(r for r in hist if r.get("kind")=="COARSE_DONOR").get("cutoff_inc") or 452); rows=[]
for fr in donor["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 p=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))): rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/"C3_PEAKB_R10_FINAL_RF_u_FROM_ZERO_20261229.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=(float(final["u2_end_mm"]),float(final["rf2_end_kN"]))
fx=list(csv.DictReader((HERE/"c3_final_harvest_20261226/C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv").open(encoding="utf-8"))); fixed=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in fx]; fpk=max(fixed,key=lambda p:p[1])
th=list(csv.DictReader((HERE/"C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv").open(encoding="utf-8"))); thesis=[(float(r["u2_end_mm"]),float(r["rf2_end_kN"])) for r in th]; tpk=max(thesis,key=lambda p:p[1])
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
 fig=Figure(figsize=(14.5,10.5),dpi=110,facecolor="white"); canvas=FigureCanvasAgg(fig)
 fig.text(0.5,0.95,"Case 3 R10 1431899 — STOPPED_ITERATION_CAP deterministic stop; final accepted cycle 26",ha="center",va="center",fontsize=18,fontweight="bold")
 fig.text(0.5,0.91,"u2 0.22656895 mm · RF2 2.1570986 kN = 45.3593% peak 4.7555836 kN · NOT severed (threshold 0.23777918 kN)",ha="center",va="center",fontsize=12,color="#333333")
 fig.text(0.5,0.875,"60,499 elems · snaps 0 for this run · healing 0/0 · iteration cap 100 reached after 26 accepted cycles; c27 att3 rejected coverage (secondary hotspot outside refined / 4 coarse-ahead elems)",ha="center",va="center",fontsize=9.8,color="#333333")
 ax=fig.add_axes([0.26,0.09,0.48,0.70]); ax.set_xlim(0,65); ax.set_ylim(0,120); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.08,antialiased=False)); ax.set_title("Final accepted mesh — mesh only (cycle 26)",fontsize=16,pad=10); outp=OUT/"C3_R10_FINAL_cycle26_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final accepted phase-field damage — damage only",fontsize=16,pad=10); cax=fig.add_axes([0.77,0.09,0.015,0.70]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/"C3_R10_FINAL_cycle26_damage_only.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def axp(ax,zoom):
 ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.7,label=f"Fixed Case3 BAND8 1431457 (peak {fpk[1]:.6f} kN, complete fracture)")
 ax.plot([p[0] for p in thesis],[p[1] for p in thesis],color="#1f77b4",lw=1.5,label=f"Previous thesis incremental R5 (peak {tpk[1]:.6f} kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Case 3 R10 1431899 (solver peak {peak[1]:.8f} kN, stop {term[1]:.8f} kN)")
 ax.set_xlim((0,0.245) if zoom else (0,0.26)); ax.set_ylim(0,5.4); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
a=fig.add_axes([0.07,0.55,0.90,0.36]); axp(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5)
b=fig.add_axes([0.07,0.10,0.90,0.36]); axp(b,True); b.set_title("Peak/post-peak zoom",fontsize=11); b.legend(loc="lower left",fontsize=7.5)
fig.text(0.5,0.965,"Case 3 R10 1431899 RF-u overlay from (0,0): fixed, previous thesis incremental, Case 3 R10",ha="center",va="center",fontsize=14,fontweight="bold"); overlay=OUT/"C3_R10_FINAL_RF_u_OVERLAY_20261229.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
def sm(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
rejl=[r for r in cc if r.get("accepted")!="true" and r.get("kind")=="CYCLE_ATTEMPT"]
conn={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; conn.update({int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}); good={e for e,v in de.items() if v>=0.5}; hi={n:d for n,d in dn.items() if d>=0.5}; tip=max([(nodes[n][0],nodes[n][1],hi[n]) for n in hi],key=lambda x:x[0]) if hi else None
adj={n:set() for n in hi}
for e,c in conn.items():
 if de.get(e,0)>=.5 or all(i in hi for i in c):
  g=[i for i in c if i in adj]
  for a in g:
   for b in g:
    if b!=a: adj[a].add(b)
seen=set(); comps=[]
for n in adj:
 if n in seen: continue
 st=[n]; seen.add(n); comp=[]
 while st:
  u=st.pop(); comp.append(u)
  for v in adj[u]:
   if v not in seen: seen.add(v); st.append(v)
 comps.append(comp)
comps.sort(key=len,reverse=True)
cm=[{"size":len(c),"x_max":round(max(nodes[i][0] for i in c),3),"y_min":round(min(nodes[i][1] for i in c),3),"y_max":round(max(nodes[i][1] for i in c),3),"peak_d":round(max(dn[i] for i in c),3)} for c in comps[:6]]
ex=[(nodes[n][1],d) for n,d in dn.items() if nodes[n][0]>=64.5 and d>=0.5]
# latest rejected snapshot stats
sr=json.loads((EV/"attempts"/rej[-1]["attempt_id"]/"mesh_damage_snapshot.json").read_text()); nr={int(n[0]):(float(n[1]),float(n[2])) for n in sr["nodes"]}; dr={int(x[0]):float(x[1]) for x in sr["d_node"]}; h_hi=[(nr[n][0],nr[n][1],d) for n,d in dr.items() if d>=0.5]; tip_r=max(h_hi,key=lambda x:x[0]) if h_hi else None
crack={"damaged_elems_d_ge_0p5":len(good),"components":len(comps),"largest_components":cm,"tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"right_edge_exit_nodes_d_ge_0p5":len(ex),"right_edge_exit_y_mm":round(ex[0][0],3) if ex else None,"central_hole_arrival":False,"latest_rejected_attempt":rej[-1]["attempt_id"],"latest_rejected_tip_max_x_mm":[round(x,6) for x in tip_r] if tip_r else None,"latest_rejected_reasons":rej[-1].get("rejection_reasons"),"path_summary":f"Final accepted c26: {len(comps)} d>=0.5 component(s); largest {cm[0]['size']} nodes maxx {cm[0]['x_max']} tip {tuple(round(x,3) for x in tip[:2]) if tip else None}; right-edge exit nodes {len(ex)}; secondary hotspot outside-refined issue appears in c27 rejected attempts (att1-3), latest rejected max-x tip {tuple(round(x,3) for x in tip_r[:2]) if tip_r else None}. NOT severed at RF2 {term[1]:.8f} kN={100*term[1]/4.7555836:.4f}% peak."}
metrics={"schema":"C3_R10_1431899_HARVEST_V1","date":"2026-12-29","case_id":"case3","pbs":{"job_id":"1431899.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_R10","queue":"longq","state":"F","exit_status":0,"walltime":"06:25:30","walltime_sec":23130,"cput":"06:22:48","cput_sec":22968,"mem_kb":26869652,"exec_host":"mnode005/1"},"status":summ["status"],"termination_reason":summ["termination_reason"],"severed":False,"complete_fracture_reached":False,"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"last_accepted_status":final["status"],"iteration_cap":{"cap":summ.get("iteration_cap"),"attempts_total_rows":summ.get("attempts_total_rows"),"cycle_attempts_used":summ.get("cycle_attempts_used"),"accepted_cycles":summ.get("accepted_cycles"),"rejected_attempts_count":summ.get("rejected_attempts_count"),"resume_epoch":summ.get("resume_epoch") if "resume_epoch" in summ else None},"peak":{"solver_increment_rf2_kN":peak[1],"solver_u2_mm":peak[0],"retained_gate_peak_rf2_kN":4.7555836,"fixed_peak_rf2_kN":fpk[1],"previous_thesis_peak_rf2_kN":tpk[1]},"final":{"u2_mm":term[0],"rf2_kN":term[1],"pct_of_gate_peak":100*term[1]/4.7555836,"pct_of_solver_peak":100*term[1]/peak[1],"severance_threshold_kN":0.23777918,"severed":False},"guard":{"total_rejected":len(rej),"status_counts":{s:sum(1 for r in rej if r.get("status")==s) for s in sorted(set(r.get("status") for r in rej))},"coverage_enlarge_events":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),"coverage_halve_events":sum(1 for r in rej if r.get("status")=="REJECTED_COVERAGE_GUARD" and r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),"gate_breach_halves":sum(1 for r in rej if r.get("status")=="REJECTED_GATE_BREACH"),"path_ahead_failed_attempts":sum(1 for r in rej if r.get("path_ahead_guard_passed") is False),"cycle27_rejections":[[r["attempt_id"],r.get("status"),r.get("coverage_enlarge_level"),r.get("rejection_reasons")] for r in rej if int(r.get("cycle") or 0)==27],"stop":"ITERATION_CAP_REACHED_DETERMINISTIC_STOP"},"snaps":{"snap_exception_rows":sum(1 for r in hist if r.get("snap_exception_applied")),"accepted_documented_snap_cycles":[[int(r["cycle"]),r["attempt_id"],r.get("status")] for r in acc if r.get("snap_exception_applied")],"note":"No physical snap stop in R10; stop was deterministic iteration cap."},"healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},"elements":{"donor":int(next(r for r in hist if r.get("kind")=="COARSE_DONOR").get("elems") or 0),"final_accepted":int(final["elems"]),"final_q4":len(snap["quads"]),"final_t3":len(snap["tris"]),"final_nodes":len(snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in acc),"max_rejected":max(int(r["elems"]) for r in rej if r.get("elems"))},"cost":{"total_rows":len(cc),"solver_sec":sm(cc,"abaqus_solve_sec"),"preprocessing_sec":sm(cc,"preprocessing_sec"),"postprocess_sec":sm(cc,"postprocess_sec"),"total_cycle_sec":sm(cc,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rejl,"total_cycle_sec"),"rejected_solver_sec":sm(rejl,"abaqus_solve_sec"),"recorded_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},"rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rows),"peak":list(peak),"terminal":list(term)},"crack_path":crack,"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},"diagnosis":{"generic":"R10 stopped at deterministic iteration cap100 because _cycle_attempts_used counted inherited attempts from all prior resume epochs (epochs0-8 total94 plus epoch9 6) instead of current continuation epoch9 (6/100). Cycle27 att3 was an ordinary coverage-guard rejection (damage outside refined10 maxd1, one secondary hotspot outside refined, 4 coarse-ahead elems maxh .54965); no receiver/convergence crash. Fix counts cycle attempts only in current resume_epoch, restoring full per-continuation budget."},"model_used":"Command Code coordinator for harvest/diagnosis/tests/fix/PAD/submission; free model stealth/glyph-cluster:free used guarded-SSH qstat/final-state inspection."}
(OUT/"C3_R10_HARVEST_20261229.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"peak":peak,"final":term,"iteration_cap":metrics["iteration_cap"],"guard":{k:v for k,v in metrics["guard"].items() if k!="cycle27_rejections"},"elements":metrics["elements"],"cost":{k:v for k,v in metrics["cost"].items() if k!="recorded_totals"},"crack":crack},indent=2)[:4500])
