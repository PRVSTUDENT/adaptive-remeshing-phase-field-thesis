import csv,gzip,json,math
from pathlib import Path
from collections import defaultdict
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; OUT=HERE/"c3_r9_1431836_harvest_20261229"; EV=OUT/"evidence"
summ=json.loads((EV/"run_summary.json").read_text()); hist=json.loads((EV/"full_history.json").read_text())["rows"]
acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
donor=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(next(r for r in hist if r.get("kind")=="COARSE_DONOR").get("cutoff_inc") or 452)
rows=[]
for fr in donor["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 p=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))): rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/"C3_PEAKB_R9_FINAL_RF_u_FROM_ZERO_20261229.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=(float(acc[-1]["u2_end_mm"]),float(acc[-1]["rf2_end_kN"])); final=acc[-1]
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
 fig.text(0.5,0.95,"Case 3 R9 1431836 — STOPPED_PHYSICAL_SNAP_EVENT after max halvings 3; final accepted cycle 25",ha="center",va="center",fontsize=18,fontweight="bold")
 fig.text(0.5,0.91,"u2 0.21406895 mm · RF2 2.2171542 kN = 46.6221% peak 4.7555836 kN · NOT severed (threshold 0.23777918 kN)",ha="center",va="center",fontsize=12,color="#333333")
 fig.text(0.5,0.875,"56,166 elems · c26 att6 path-tip-jump 11.422235 mm > 6.84 mm on secondary re-nucleated 8-node component (46.95,51.62); primary crack unchanged at (35.53,62.69)",ha="center",va="center",fontsize=10.5,color="#333333")
 ax=fig.add_axes([0.26,0.09,0.48,0.70]); ax.set_xlim(0,65); ax.set_ylim(0,120); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.08,antialiased=False)); ax.set_title("Final accepted mesh — mesh only (cycle 25)",fontsize=16,pad=10); outp=OUT/"C3_R9_FINAL_cycle25_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final accepted phase-field damage — damage only",fontsize=16,pad=10); cax=fig.add_axes([0.77,0.09,0.015,0.70]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/"C3_R9_FINAL_cycle25_damage_only.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def axp(ax,zoom):
 ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.7,label=f"Fixed Case3 BAND8 1431457 (peak {fpk[1]:.6f} kN, complete fracture)")
 ax.plot([p[0] for p in thesis],[p[1] for p in thesis],color="#1f77b4",lw=1.5,label=f"Previous thesis incremental R5 (peak {tpk[1]:.6f} kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Case 3 R9 1431836 (solver peak {peak[1]:.8f} kN, stop {term[1]:.8f} kN)")
 ax.set_xlim((0,0.23) if zoom else (0,0.25)); ax.set_ylim(0,5.4); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
a=fig.add_axes([0.07,0.55,0.90,0.36]); axp(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5)
b=fig.add_axes([0.07,0.10,0.90,0.36]); axp(b,True); b.set_title("Peak/post-peak zoom",fontsize=11); b.legend(loc="lower left",fontsize=7.5)
fig.text(0.5,0.965,"Case 3 R9 1431836 RF-u overlay from (0,0): fixed, previous thesis incremental and Case 3 R9",ha="center",va="center",fontsize=14,fontweight="bold"); overlay=OUT/"C3_R9_FINAL_RF_u_OVERLAY_20261229.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
def sm(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
rejl=[r for r in cc if r.get("accepted")!="true" and r.get("kind")=="CYCLE_ATTEMPT"]
conn={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; conn.update({int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}); good={e for e,v in de.items() if v>=0.5}; hi={n:d for n,d in dn.items() if d>=0.5}; tip=max([(nodes[n][0],nodes[n][1],hi[n]) for n in hi],key=lambda x:x[0]) if hi else None
ex=[(nodes[n][1],d) for n,d in dn.items() if nodes[n][0]>=64.9 and d>=0.5]
# final rejected snapshot secondary component summary
snap_r=json.loads((EV/"attempts"/rej[-1]["attempt_id"]/"mesh_damage_snapshot.json").read_text()); nodes_r={int(n[0]):(float(n[1]),float(n[2])) for n in snap_r["nodes"]}; dn_r={int(x[0]):float(x[1]) for x in snap_r["d_node"]}
rej_tip=max([(nodes_r[n][0],nodes_r[n][1],d) for n,d in dn_r.items() if d>=0.5],key=lambda x:x[0])
rej_high_region=[(nodes_r[n][0],nodes_r[n][1],d) for n,d in dn_r.items() if d>=0.5 and nodes_r[n][0]>36.5]
crack={"damaged_elems_d_ge_0p5":len(good),"components":1,"tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"central_hole_arrival":False,"right_edge_exit_nodes_d_ge_0p5":len(ex),"right_edge_exit_y_mm":round(ex[0][0],3) if ex else None,"right_side_max_d":0.0,"path_summary":f"Final accepted c25: single primary d>=0.5 component, max-x tip {tuple(round(x,3) for x in tip[:2]) if tip else None}; no right-edge exit (nodes {len(ex)}); no secondary d>=0.5 re-nucleated component. Final rejected c26 att6 snapshot: primary component unchanged; new disconnected secondary component 8 nodes at x46.48-46.95,y51.31-51.74 peak_d 0.567 with max-x tip {tuple(round(x,3) for x in rej_tip)}; this secondary re-nucleation causes path_tip_jump 11.422235mm>6.84mm. NOT severed at RF2 {term[1]:.8f} kN={100*term[1]/4.7555836:.4f}% peak."}
metrics={"schema":"C3_R9_1431836_HARVEST_V1","date":"2026-12-29","case_id":"case3","pbs":{"job_id":"1431836.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R9","queue":"longq","state":"F","exit_status":0,"walltime":"05:06:09","walltime_sec":18369,"cput":"05:03:59","cput_sec":18239,"mem_kb":27915700,"exec_host":"mnode005/0"},"status":summ["status"],"termination_reason":summ["termination_reason"],"severed":False,"complete_fracture_reached":False,"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"last_accepted_status":final["status"],"peak":{"solver_increment_rf2_kN":peak[1],"solver_u2_mm":peak[0],"retained_gate_peak_rf2_kN":4.7555836,"fixed_peak_rf2_kN":fpk[1],"previous_thesis_peak_rf2_kN":tpk[1]},"final":{"u2_mm":term[0],"rf2_kN":term[1],"pct_of_gate_peak":100*term[1]/4.7555836,"pct_of_solver_peak":100*term[1]/peak[1],"severance_threshold_kN":0.23777918,"severed":False},"guard":{"total_rejected":len(rej),"status_counts":{s:sum(1 for r in rej if r.get("status")==s) for s in sorted(set(r.get("status") for r in rej))},"coverage_enlarge_events":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),"coverage_halve_events":sum(1 for r in rej if r.get("status")=="REJECTED_COVERAGE_GUARD" and r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),"gate_breach_halves":sum(1 for r in rej if r.get("status")=="REJECTED_GATE_BREACH"),"path_ahead_failed_attempts":sum(1 for r in rej if r.get("path_ahead_guard_passed") is False),"final_attempt":rej[-1]["attempt_id"],"final_reasons":rej[-1].get("rejection_reasons"),"recent_cycle26_rejections":[[r["attempt_id"],r.get("status"),r.get("rejection_reasons")] for r in rej if int(r.get("cycle") or 0)==26]},"snaps":{"snap_exception_rows":sum(1 for r in hist if r.get("snap_exception_applied")),"accepted_documented_snap_cycles":[[int(r["cycle"]),r["attempt_id"],r.get("status")] for r in acc if r.get("snap_exception_applied")],"note":"No physical snap stop at c25; terminal enum STOPPED_PHYSICAL_SNAP_EVENT used by driver to preserve physical snapshot for review at max-halving gate exit."},"healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},"elements":{"donor":int(next(r for r in hist if r.get("kind")=="COARSE_DONOR").get("elems") or 0),"final_accepted":int(final["elems"]),"final_q4":len(snap["quads"]),"final_t3":len(snap["tris"]),"final_nodes":len(snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in acc),"max_rejected":max(int(r["elems"]) for r in rej if r.get("elems"))},"cost":{"total_rows":len(cc),"solver_sec":sm(cc,"abaqus_solve_sec"),"preprocessing_sec":sm(cc,"preprocessing_sec"),"postprocess_sec":sm(cc,"postprocess_sec"),"total_cycle_sec":sm(cc,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rejl,"total_cycle_sec"),"rejected_solver_sec":sm(rejl,"abaqus_solve_sec"),"recorded_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},"rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rows),"peak":list(peak),"terminal":list(term)},"crack_path":crack,"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},"diagnosis":{"generic":"Secondary disconnected re-nucleated damage component (8 nodes around central-hole rim 46.5,51.5, dmax .567) becomes max-x tip under V2 max-x-across-components rule; donor primary tip unchanged at 35.53,62.69; false jump 11.42mm>6.84. Path-ahead jump should be evaluated on primary/dominant component containing previous primary tip, while secondary components are logged/refined."},"model_used":"Command Code coordinator for harvest/fix/publish; free model stealth/glyph-cluster:free used for qstat/final-state inspection."}
metrics["pbs"]["job_name"]="PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC6L0_PEAKB_FIX_LQ64_R9"
(OUT/"C3_R9_HARVEST_20261229.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"peak":peak,"final":term,"guard":{k:v for k,v in metrics["guard"].items() if k not in ("recent_cycle26_rejections",)},"elements":metrics["elements"],"cost":{k:v for k,v in metrics["cost"].items() if k!="recorded_totals"},"crack":crack},indent=2)[:4500])
