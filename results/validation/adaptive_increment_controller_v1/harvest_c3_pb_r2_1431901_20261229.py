import csv,gzip,json,math
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; OUT=HERE/"c3_pb_r2_1431901_harvest_20261229"; EV=OUT/"evidence"
cp=json.loads((EV/"checkpoint.json").read_text()); hist=json.loads((EV/"full_history.json").read_text())["rows"]; acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]; final=acc[-1]; donor=cp["donor"]
pbslog=(EV/"submit_PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_C4_R2.log").read_text(encoding="utf-8"); lines=pbslog.splitlines(); fail_line=next(l for l in lines if "DONOR_H_GUARD_UNSATISFIED" in l)
dr=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(next(r for r in hist if r.get("kind")=="COARSE_DONOR").get("cutoff_inc") or 452)
rows=[]
for fr in dr["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 p=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))): rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/"C3_PB_R2_C4_FINAL_RF_u_FROM_ZERO_20261229.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=(float(donor["u2_mm"]),float(donor["rf2_kN"]))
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
 fig.text(0.5,0.95,"Fresh Case 3 PB R2 1431901 — PBS F Exit 1 preprocessing crash at cycle 5 att6; final accepted cycle 4",ha="center",va="center",fontsize=18,fontweight="bold")
 fig.text(0.5,0.91,"u2 0.086628874 mm · RF2 4.0984402 kN = 84.954% peak 4.8243558 kN · NOT severed (threshold 0.241217785 kN)",ha="center",va="center",fontsize=12,color="#333333")
 fig.text(0.5,0.875,"55,903 elems · c4 single primary 1,896-node component tip (20.16,69.01); c5 att1-5 rejected; att6 crash: DONOR_H_GUARD_UNSATISFIED h_max 0.146325 > 0.1425 at x24.15,y64.05",ha="center",va="center",fontsize=10.5,color="#333333")
 ax=fig.add_axes([0.26,0.09,0.48,0.70]); ax.set_xlim(0,65); ax.set_ylim(0,120); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.08,antialiased=False)); ax.set_title("Final accepted mesh — mesh only (cycle 4)",fontsize=16,pad=10); outp=OUT/"C3_PB_R2_1431901_cycle04_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final accepted phase-field damage — damage only",fontsize=16,pad=10); cax=fig.add_axes([0.77,0.09,0.015,0.70]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/"C3_PB_R2_1431901_cycle04_damage_only.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def axp(ax,zoom):
 ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.7,label=f"Fixed Case3 BAND8 1431457 (peak {fpk[1]:.6f} kN, complete fracture)")
 ax.plot([p[0] for p in thesis],[p[1] for p in thesis],color="#1f77b4",lw=1.5,label=f"Previous thesis incremental R5 (peak {tpk[1]:.6f} kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Fresh Case3 PB 1431901 (solver peak {peak[1]:.8f} kN, final accepted {term[1]:.8f} kN)")
 ax.set_xlim((0,0.10) if zoom else (0,0.25)); ax.set_ylim(0,5.4); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
a=fig.add_axes([0.07,0.55,0.90,0.36]); axp(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5)
b=fig.add_axes([0.07,0.10,0.90,0.36]); axp(b,True); b.set_title("Peak/early-post-peak zoom",fontsize=11); b.legend(loc="lower left",fontsize=7.5)
fig.text(0.5,0.965,"Fresh Case 3 PB R2 1431901 RF-u overlay from (0,0): fixed, previous thesis incremental, fresh PB accepted cycles",ha="center",va="center",fontsize=14,fontweight="bold"); overlay=OUT/"C3_PB_R2_1431901_RF_u_OVERLAY_20261229.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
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
cm=[{"size":len(c),"x_max":round(max(nodes[i][0] for i in c),3),"y_min":round(min(nodes[i][1] for i in c),3),"y_max":round(max(nodes[i][1] for i in c),3),"peak_d":round(max(dn[i] for i in c),3)} for c in comps[:4]]
ex=[(nodes[n][1],d) for n,d in dn.items() if nodes[n][0]>=64.5 and d>=0.5]
crack={"damaged_elems_d_ge_0p5":len(good),"components":len(comps),"largest_components":cm,"tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"right_edge_exit_nodes_d_ge_0p5":len(ex),"right_edge_exit_y_mm":round(ex[0][0],3) if ex else None,"central_hole_arrival":False,"path_summary":f"Final accepted c4: single primary d>=0.5 component ({cm[0]['size']} nodes), tip {tuple(round(x,3) for x in tip[:2]) if tip else None}; no secondary component and no right-edge exit. Job crashed during preprocessing for c5 att6 (no solved snapshot); latest rejected c5 att5 snapshot exists (coarse-ahead 12 elems maxh .227585). NOT severed at RF2 {term[1]:.8f} kN={100*term[1]/4.8243558:.4f}% gate peak."}
metrics={"schema":"C3_PB_R2_1431901_HARVEST_V1","date":"2026-12-29","case_id":"case3","pbs":{"job_id":"1431901.mmaster02","job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_PB_C4_R2","queue":"longq","state":"F","exit_status":1,"walltime":"04:43:09","walltime_sec":16989,"cput":"04:41:00","cput_sec":16860,"mem_kb":23220572,"exec_host":"mnode005/0"},"status":"PBS_F_EXIT1_NONFATAL_PREPROCESSING_CRASH","termination_reason":"DONOR_H_GUARD_UNSATISFIED_RECEIVER_H_MAX_0.146325_GT_0.1425_AT_CAP13_ENLARGE5","run_summary_written":False,"checkpoint_status":"RUNNING","severed":False,"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"peak":{"solver_increment_rf2_kN":peak[1],"solver_u2_mm":peak[0],"retained_peak_rf2_kN":4.8243558,"fixed_peak_rf2_kN":fpk[1],"previous_thesis_peak_rf2_kN":tpk[1]},"final":{"u2_mm":term[0],"rf2_kN":term[1],"pct_of_retained_peak":100*term[1]/4.8243558,"pct_of_solver_peak":100*term[1]/peak[1],"severance_threshold_kN":0.241217785,"severed":False},"failure":{"phase":"PREPROCESSING","attempt_id":"cycle05_att06_h0_r1","coverage_enlarge_level":5,"halving_level":0,"error":"RuntimeError: DONOR_H_GUARD_UNSATISFIED: receiver band h_max=0.1463253363694932 > allowed 0.1425 (iterations_used=13, required=4, cap=13, post_repair_passes=0)","worst":[{"h":0.146325,"eid":39710,"cx":24.150075,"cy":64.048507},{"h":0.143927,"eid":39743,"cx":24.820243,"cy":63.8266},{"h":0.143328,"eid":39688,"cx":24.205097,"cy":64.127831},{"h":0.142241,"eid":64201,"cx":15.798561,"cy":63.606126},{"h":0.142241,"eid":64196,"cx":15.807646,"cy":63.726982}],"pbs_log_line":fail_line,"latest_rejected_attempt":"cycle05_att05_h0_r1","latest_rejected_reasons":rej[-1].get("rejection_reasons"),"failure_snapshot":"MISSING (preprocessing crashed before attempt snapshot; accepted c4 and att5 snapshots preserved)"},"guard":{"total_rejected":len(rej),"status_counts":{s:sum(1 for r in rej if r.get("status")==s) for s in sorted(set(r.get("status") for r in rej))},"coverage_enlarge_events":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),"coverage_halve_events":sum(1 for r in rej if r.get("status")=="REJECTED_COVERAGE_GUARD" and r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),"gate_breach_halves":sum(1 for r in rej if r.get("status")=="REJECTED_GATE_BREACH"),"path_ahead_failed_attempts":sum(1 for r in rej if r.get("path_ahead_guard_passed") is False),"cycle5_rejections":[[r["attempt_id"],r.get("status"),r.get("coverage_enlarge_level"),r.get("rejection_reasons")] for r in rej if int(r.get("cycle") or 0)==5],"crash_attempt":"cycle05_att06_h0_r1 DONOR_H_GUARD_UNSATISFIED"},"snaps":{"snap_exception_rows":sum(1 for r in hist if r.get("snap_exception_applied")),"accepted_documented_snap_cycles":[[int(r["cycle"]),r["attempt_id"],r.get("status")] for r in acc if r.get("snap_exception_applied")],"note":"No physical snap stop; PBS crash left checkpoint RUNNING and no final snapshot for crashed attempt."},"healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},"elements":{"donor":int(next(r for r in hist if r.get("kind")=="COARSE_DONOR").get("elems") or 0),"final_accepted":int(final["elems"]),"final_q4":len(snap["quads"]),"final_t3":len(snap["tris"]),"final_nodes":len(snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in acc),"max_rejected":max(int(r["elems"]) for r in rej if r.get("elems"))},"cost":{"total_rows":len(cc),"solver_sec":sm(cc,"abaqus_solve_sec"),"preprocessing_sec":sm(cc,"preprocessing_sec"),"postprocess_sec":sm(cc,"postprocess_sec"),"total_cycle_sec":sm(cc,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rejl,"total_cycle_sec"),"rejected_solver_sec":sm(rejl,"abaqus_solve_sec"),"recorded_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},"rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rows),"peak":list(peak),"terminal":list(term)},"crack_path":crack,"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},"diagnosis":{"generic":"Receiver h-guard failure at enlarge level5 cap13 (base iterations8+level5) while 13 passes had not converged for new outer boundary elements; prior note shows late red-green T3 needs extra convergence pass. Fix gives two extra refinement passes per enlargement level (cap18 at level5) and wraps preprocessing exceptions into structured SOLVER_FAILED/PREPROCESSING result so PBS job cannot Exit1 on receiver guard failure."},"model_used":"Command Code coordinator for harvest/diagnosis/tests/fix/PAD/submission; free model stealth/glyph-cluster:free used guarded-SSH qstat/final-state inspection."}
(OUT/"C3_PB_R2_1431901_HARVEST_20261229.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"peak":peak,"final":term,"failure":metrics["failure"],"guard":{k:v for k,v in metrics["guard"].items() if k!="cycle5_rejections"},"elements":metrics["elements"],"cost":{k:v for k,v in metrics["cost"].items() if k!="recorded_totals"},"crack":crack},indent=2)[:4500])
