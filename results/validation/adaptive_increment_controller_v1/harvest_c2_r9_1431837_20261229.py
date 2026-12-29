import csv,gzip,json,math
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; OUT=HERE/"c2_r9_1431837_harvest_20261229"; EV=OUT/"evidence"
summ=json.loads((EV/"run_summary.json").read_text()); hist=json.loads((EV/"full_history.json").read_text())["rows"]; acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]; final=acc[-1]
donor=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(next(r for r in hist if r.get("kind")=="COARSE_DONOR").get("cutoff_inc") or 311)
rows=[]
for fr in donor["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 p=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))): rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/"C2_V21DISC6L0_R9_FINAL_RF_u_FROM_ZERO_20261229.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=(float(final["u2_end_mm"]),float(final["rf2_end_kN"]))
fx=list(csv.DictReader((HERE/"c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv").open(encoding="utf-8")))
def getf(r):
 for n in ("u2_mm","u2","u2_mm_"):
  if n in r: return float(r[n])
fixed=[(getf(r),float(r.get("rf2_kn") if r.get("rf2_kn") is not None else r.get("rf2_kN"))) for r in fx]; fpk=max(fixed,key=lambda p:p[1])
ph=json.loads((HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_fresh/full_history.json").read_text())["rows"]; pa=sorted([r for r in ph if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"])); prev=[(0.0,0.0)]+[(float(r.get("u2_end_mm") or 0),float(r.get("rf2_end_kN") or 0)) for r in pa]; ppk=max(prev,key=lambda p:p[1])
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
 fig.text(0.5,0.95,"Case 2 R9 1431837 — STOPPED_COVERAGE_GUARD_LIMIT max enlargements 6; final accepted cycle 6",ha="center",va="center",fontsize=19,fontweight="bold")
 fig.text(0.5,0.91,"u2 0.0075651429 mm · RF2 0.47922433 kN = 92.0446% peak 0.52064362 kN · NOT severed (target 0.026032181 kN)",ha="center",va="center",fontsize=12,color="#333333")
 fig.text(0.5,0.875,"26,828 elems · snaps 0 · healing 0/0 · c7 14 rejects; final att8 4 coarse-ahead elems at x~0.998 maxh 0.003821 mm; right re-nucleated d>=0.5 tip reaches 0.9748",ha="center",va="center",fontsize=10.5,color="#333333")
 ax=fig.add_axes([0.33,0.10,0.34,0.70]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.10,antialiased=False)); ax.set_title("Final accepted mesh — mesh only (cycle 6)",fontsize=16,pad=10); outp=OUT/"C2_R9_FINAL_cycle06_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final accepted phase-field damage — damage only",fontsize=16,pad=10); cax=fig.add_axes([0.69,0.10,0.015,0.70]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/"C2_R9_FINAL_cycle06_damage_only.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def axp(ax,zoom):
 ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.7,label=f"Clean fixed mesh 1431472 (peak {fpk[1]:.6f} kN, complete fracture)")
 ax.plot([p[0] for p in prev],[p[1] for p in prev],color="#1f77b4",lw=1.5,label=f"Previous thesis disc incremental (peak {ppk[1]:.6f} kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Case 2 R9 1431837 (solver peak {peak[1]:.8f} kN, stop {term[1]:.8f} kN)")
 ax.set_xlim((0,0.0083) if zoom else (0,0.010)); ax.set_ylim(0,0.58); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
a=fig.add_axes([0.07,0.55,0.90,0.36]); axp(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5)
b=fig.add_axes([0.07,0.10,0.90,0.36]); axp(b,True); b.set_title("Peak/post-peak zoom",fontsize=11); b.legend(loc="upper left",fontsize=7.5)
fig.text(0.5,0.965,"Case 2 R9 1431837 RF-u overlay from (0,0): clean fixed, previous thesis incremental and Case 2 R9",ha="center",va="center",fontsize=14,fontweight="bold"); overlay=OUT/"C2_R9_FINAL_RF_u_OVERLAY_20261229.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
def sm(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
rejl=[r for r in cc if r.get("accepted")!="true" and r.get("kind")=="CYCLE_ATTEMPT"]
hi={n:d for n,d in dn.items() if d>=0.5}; tip=[nodes[n][0] for n in hi]; tipmax=(nodes[max(hi,key=lambda n:nodes[n][0])][0],nodes[max(hi,key=lambda n:nodes[n][0])][1],hi[max(hi,key=lambda n:nodes[n][0])]) if hi else None
right=[(nodes[n][0],nodes[n][1],d) for n,d in dn.items() if nodes[n][0]>0.69 and d>=0.15]; ext=[(nodes[n][1],d) for n,d in dn.items() if nodes[n][0]>=0.99 and d>=0.5]
# final rejected att8 summary
snap_r=json.loads((EV/"attempts"/rej[-1]["attempt_id"]/"mesh_damage_snapshot.json").read_text()); nr={int(n[0]):(float(n[1]),float(n[2])) for n in snap_r["nodes"]}; dr={int(x[0]):float(x[1]) for x in snap_r["d_node"]}; hir={n:d for n,d in dr.items() if d>=0.5}; tipr=None
if hir:
 nt=max(hir,key=lambda n:nr[n][0]); tipr=(nr[nt][0],nr[nt][1],hir[nt])
extr=[(nr[n][1],d) for n,d in dr.items() if nr[n][0]>=0.99 and d>=0.5]
crack={"latest_accepted_cycle":6,"accepted_tip_closest_hole_mm":[0.59081229816,0.56939717621],"accepted_tip_maxx_d_ge_0p5_mm":[round(tipmax[0],6),round(tipmax[1],6),round(tipmax[2],4)] if tipmax else None,"right_side_max_d":round(max((x[2] for x in right),default=0.0),4),"right_side_nodes_d_ge_0p5":sum(1 for n,d in dn.items() if nodes[n][0]>0.69 and d>=0.5),"right_side_nodes_d_ge_0p15":len(right),"right_edge_exit_nodes_d_ge_0p5":len(ext),"right_edge_exit_y_mm":round(ext[0][0],3) if ext else None,"re_nucleation_point":[0.773245,0.647703],"final_rejected_attempt":rej[-1]["attempt_id"],"final_rejected_tip_maxx_d_ge_0p5_mm":[round(x,6) for x in tipr] if tipr else None,"final_rejected_right_edge_exit_nodes_d_ge_0p5":len(extr),"path_summary":f"Accepted c6: main central-hole component (440 nodes, maxx .6082) + right-rim re-nucleated component (45 nodes, maxx .773245, maxd .9702); no right-edge exit. Final rejected c7 att8: right component grew to 786 nodes maxx {tipr[0]:.4f} at y {tipr[1]:.4f} (main component 440 nodes); 4 coarse-ahead elements at x~0.998,y0.622-0.637,maxh .003821mm (slightly >l0/2=.00375) just outside V2 enlargement envelope; no right-edge exit d>=0.5 nodes {len(extr)}. NOT severed at RF2 {term[1]:.8f} kN={100*term[1]/0.52064362:.4f}% peak."}
metrics={"schema":"C2_R9_1431837_HARVEST_V1","date":"2026-12-29","case_id":"case2","pbs":{"job_id":"1431837.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R9","queue":"longq","state":"F","exit_status":0,"walltime":"08:38:21","walltime_sec":31101,"cput":"08:33:06","cput_sec":30786,"mem_kb":34893436,"exec_host":"mnode005/1"},"status":summ["status"],"termination_reason":summ["termination_reason"],"severed":False,"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"peak":{"solver_increment_rf2_kN":peak[1],"solver_u2_mm":peak[0],"retained_peak_rf2_kN":0.52064362,"fixed_peak_rf2_kN":fpk[1],"previous_thesis_peak_rf2_kN":ppk[1]},"final":{"u2_mm":term[0],"rf2_kN":term[1],"pct_of_retained_peak":100*term[1]/0.52064362,"pct_of_solver_peak":100*term[1]/peak[1],"severance_threshold_kN":0.026032181,"severed":False},"crack_path":crack,"snaps":[],"healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},"guard":{"total_rejected":len(rej),"status_counts":{s:sum(1 for r in rej if r.get("status")==s) for s in sorted(set(r.get("status") for r in rej))},"coverage_enlarge_events":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),"coverage_halve_events":sum(1 for r in rej if r.get("status")=="REJECTED_COVERAGE_GUARD" and r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),"gate_breach_halves":sum(1 for r in rej if r.get("status")=="REJECTED_GATE_BREACH"),"path_ahead_failed_attempts":sum(1 for r in rej if r.get("path_ahead_guard_passed") is False),"final_attempt":rej[-1]["attempt_id"],"final_reasons":rej[-1].get("rejection_reasons"),"rejections":[[int(r["cycle"]),r["attempt_id"],r.get("status"),r.get("halving_level"),r.get("coverage_enlarge_level"),r.get("rejection_reasons")] for r in rej]},"elements":{"donor":int(next(r for r in hist if r.get("kind")=="COARSE_DONOR").get("elems") or 0),"final_accepted":int(final["elems"]),"final_q4":len(snap["quads"]),"final_t3":len(snap["tris"]),"final_nodes":len(snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in acc),"max_rejected":max(int(r["elems"]) for r in rej if r.get("elems"))},"cost":{"total_rows":len(cc),"solver_sec":sm(cc,"abaqus_solve_sec"),"preprocessing_sec":sm(cc,"preprocessing_sec"),"postprocess_sec":sm(cc,"postprocess_sec"),"total_cycle_sec":sm(cc,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rejl,"total_cycle_sec"),"rejected_solver_sec":sm(rejl,"abaqus_solve_sec"),"recorded_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},"rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rows),"peak":list(peak),"terminal":list(term)},"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},"diagnosis":{"generic":"V2 receiver envelope max enlargements6 radius 28*l0=.21 from donor right component maxx .773 only reached x=.983; final att8 re-nucleated right component tip reached .9748 and 4 coarse-ahead elements at x~.998 (boundary) maxh .003821 just > h limit .00375 remained; path-ahead also falsely compared .9748 vs corrupted donor tip .5908 (path jump .384>.18). Fix: primary-component continuity tip guard excludes disconnected secondary component from path jump; boundary-complete receiver envelope with max enlargements8 and max_ahead36*l0 reaches plate boundary."},"model_used":"Command Code coordinator for harvest/fix/publish; free model stealth/glyph-cluster:free used for qstat/final-state inspection."}
(OUT/"C2_R9_HARVEST_20261229.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"peak":peak,"final":term,"guard":{k:v for k,v in metrics["guard"].items() if k!="rejections"},"elements":metrics["elements"],"cost":{k:v for k,v in metrics["cost"].items() if k!="recorded_totals"},"crack":crack},indent=2)[:4500])
