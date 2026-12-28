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
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; OUT=HERE/"c2_r8_1431700_harvest_20261228"; EV=OUT/"evidence"
summ=json.loads((EV/"run_summary.json").read_text()); hist=json.loads((EV/"full_history.json").read_text())["rows"]
acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
donor_obj=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(hist[0].get("cutoff_inc") or 311)
rows=[]
for fr in donor_obj["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 p=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))):
  rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/"C2_V21DISC6L0_R8_FINAL_RF_u_FROM_ZERO_20261228.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=curve[-1]; final=acc[-1]
fx=list(csv.DictReader((HERE/"c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv").open(encoding="utf-8")))
def getf(r,names):
 for n in names:
  if n in r: return float(r[n])
 raise KeyError(names)
fixed=[(getf(r,["u2_mm","u2","u2_mm_"]),getf(r,["rf2_kN","rf2_kn","rf2","RF2"])) for r in fx]; fixed_peak=max(fixed,key=lambda p:p[1])
ph=json.loads((HERE/"autonomous_driver_v1_evidence/case2_real_v21disc4l0_fresh/full_history.json").read_text())["rows"]; pa=sorted([r for r in ph if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"])); prev=[(0.0,0.0)]+[(float(r.get("u2_end_mm") or 0),float(r.get("rf2_end_kN") or 0)) for r in pa]; prev_peak=max(prev,key=lambda p:p[1])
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
 fig.text(0.5,0.95,"Case 2 R8 1431700 — STOPPED_COVERAGE_GUARD_LIMIT max halvings 10, final accepted cycle 6",ha="center",va="center",fontsize=19,fontweight="bold")
 fig.text(0.5,0.91,"u2 0.0075651429 mm · RF2 0.47922433 kN = 92.0446% peak 0.52064362 kN · NOT severed (target 0.026032181 kN)",ha="center",va="center",fontsize=12,color="#333333")
 fig.text(0.5,0.875,"26,828 elems · no snaps · healing 0/0 · c7 14 attempts rejected · V2 aligned d>=0.30 continuation R9 1431837 R",ha="center",va="center",fontsize=11,color="#333333")
 ax=fig.add_axes([0.33,0.10,0.34,0.70]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.10,antialiased=False)); ax.set_title("Final accepted mesh — mesh only (cycle 6)",fontsize=16,pad=10); outp=OUT/"C2_R8_FINAL_cycle06_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final accepted phase-field damage — damage only",fontsize=16,pad=10); cax=fig.add_axes([0.69,0.10,0.015,0.70]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/"C2_R8_FINAL_cycle06_damage_only.png"
 canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs[kind]=outp
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def axp(ax,zoom):
 ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.7,label=f"Clean fixed mesh 1431472 (peak {fixed_peak[1]:.6f} kN, complete fracture)")
 ax.plot([p[0] for p in prev],[p[1] for p in prev],color="#1f77b4",lw=1.5,label=f"Previous thesis disc incremental (peak {prev_peak[1]:.6f} kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Case 2 R8 1431700 (solver peak {peak[1]:.8f} kN, stop {term[1]:.8f} kN)")
 ax.set_xlim((0,0.0083) if zoom else (0,0.010)); ax.set_ylim(0,0.58); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9)
a=fig.add_axes([0.07,0.55,0.90,0.36]); axp(a,False); a.set_title("Full displacement range",fontsize=11); a.legend(loc="upper right",fontsize=7.5)
b=fig.add_axes([0.07,0.10,0.90,0.36]); axp(b,True); b.set_title("Peak/post-peak zoom",fontsize=11); b.legend(loc="upper left",fontsize=7.5)
fig.text(0.5,0.965,"Case 2 R8 1431700 RF-u overlay from (0,0): clean fixed, previous thesis disc incremental, improved Case 2 R8",ha="center",va="center",fontsize=14,fontweight="bold"); overlay=OUT/"C2_R8_FINAL_RF_u_OVERLAY_20261228.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
def sm(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
rejl=[r for r in cc if r.get("accepted")!="true" and r.get("kind")=="CYCLE_ATTEMPT"]
# crack state accepted c6
hi={n:d for n,d in dn.items() if d>=0.5}; tipmax=max([(nodes[n][0],nodes[n][1],hi[n]) for n in hi],key=lambda x:x[0]) if hi else None
cx,cy,hr=.65,.65,.1; right=[(nodes[n][0],nodes[n][1],d) for n,d in dn.items() if nodes[n][0]>cx+0.3*hr and abs(nodes[n][1]-cy)<1.5*hr]; exitn=[(nodes[n][0],nodes[n][1],d) for n,d in dn.items() if nodes[n][0]>=0.99 and d>=0.5]
# final rejected snapshot stats for diagnosis
s14=json.loads((EV/"attempts/cycle07_att14_h10_r3/mesh_damage_snapshot.json").read_text()); n14={int(n[0]):(float(n[1]),float(n[2])) for n in s14["nodes"]}; d14={int(x[0]):float(x[1]) for x in s14["d_node"]}; hi14={n:d for n,d in d14.items() if d>=0.5}; tip14=max([(n14[n][0],n14[n][1],hi14[n]) for n in hi14],key=lambda x:x[0]) if hi14 else None
crack={"latest_accepted_cycle":6,"accepted_tip_closest_hole_mm":[0.59081229816,0.56939717621],"accepted_tip_maxx_d_ge_0p5_mm":[round(tipmax[0],6),round(tipmax[1],6),round(tipmax[2],4)] if tipmax else None,"right_side_region_max_d":round(max((v[2] for v in right),default=0.0),4),"right_side_nodes_d_ge_0p5":sum(1 for v in right if v[2]>=0.5),"right_side_nodes_d_ge_0p15":sum(1 for v in right if v[2]>=0.15),"right_edge_exit_nodes_d_ge_0p5":len(exitn),"re_nucleation_point":[0.773245,0.647703],"right_edge_exit_y_mm":None,"final_rejected_attempt":"cycle07_att14_h10_r3","final_rejected_tip_maxx_mm":[round(tip14[0],6),round(tip14[1],6),round(tip14[2],4)] if tip14 else None,"path_summary":"Notch (0.5,0.5) -> main central-hole crack near rim node (0.5908,0.5694); right-rim re-nucleated component has grown to max-x 0.773245 at accepted c6 (maxd0.9702, 45 nodes >=0.5) and final rejected c7 att14 solver snapshot reaches max-x 0.925883 (component dominated, no right-edge exit). Driver's closest-hole tip definition reported 0.590812, causing a false -0.182433mm PATH_TIP_REGRESSION; V2 uses consistent max-x tip across components."}
guard={"total_rejected":len(rej),"status_counts":{s:sum(1 for r in rej if r.get("status")==s) for s in sorted(set(r.get("status") for r in rej))},"coverage_enlarge_events":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),"coverage_halve_events":sum(1 for r in rej if r.get("status")=="REJECTED_COVERAGE_GUARD" and r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),"gate_breach_halves":sum(1 for r in rej if r.get("status")=="REJECTED_GATE_BREACH"),"path_ahead_failed_attempts":sum(1 for r in rej if r.get("path_ahead_guard_passed") is False),"rejections":[{"cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"status":r.get("status"),"halving":r.get("halving_level"),"enlarge":r.get("coverage_enlarge_level"),"advance_mm":r.get("advance_mm"),"reasons":r.get("rejection_reasons"),"path_ahead_passed":r.get("path_ahead_guard_passed"),"path_ahead_mm":r.get("path_ahead_mm")} for r in rej]}
metrics={"schema":"C2_R8_1431700_HARVEST_V1","date":"2026-12-28","case_id":"case2","pbs":{"job_id":"1431700.mmaster02","state":"F","exit_status":0,"walltime":"11:39:33","walltime_sec":41973,"cput":"11:28:52","cput_sec":41332,"mem_kb":45112080,"exec_host":"mnode005/0"},"status":summ["status"],"termination_reason":summ["termination_reason"],"severed":bool(summ.get("severance_achieved")),"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"peak":{"solver_increment_rf2_kN":peak[1],"solver_u2_mm":peak[0],"retained_peak_rf2_kN":0.52064362,"fixed_peak_rf2_kN":fixed_peak[1],"previous_thesis_peak_rf2_kN":prev_peak[1],"delta_solver_vs_fixed_kN":peak[1]-fixed_peak[1],"delta_solver_vs_fixed_pct":100*(peak[1]-fixed_peak[1])/fixed_peak[1]},"final":{"u2_mm":term[0],"rf2_kN":term[1],"pct_of_retained_peak":100*term[1]/0.52064362,"pct_of_solver_peak":100*term[1]/peak[1],"severance_threshold_kN":0.026032181,"severed":False},"crack_path":crack,"snaps":[],"healing":{"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},"guard":guard,"elements":{"donor":int(hist[0].get("elems") or 0),"final_accepted":int(final["elems"]),"final_q4":len(snap["quads"]),"final_t3":len(snap["tris"]),"final_nodes":len(snap["nodes"]),"max_accepted":max(int(r["elems"]) for r in acc),"max_rejected":max(int(r["elems"]) for r in rej if r.get("elems"))},"cost":{"total_rows":len(cc),"solver_sec":sm(cc,"abaqus_solve_sec"),"preprocessing_sec":sm(cc,"preprocessing_sec"),"postprocess_sec":sm(cc,"postprocess_sec"),"total_cycle_sec":sm(cc,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rejl,"total_cycle_sec"),"rejected_solver_sec":sm(rejl,"abaqus_solve_sec"),"recorded_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},"rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rows),"peak":list(peak),"terminal":list(term)},"images":{"mesh_only":str(imgs["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgs["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},"diagnosis":{"coverage_nodes":{"old_threshold":0.15,"max_offending_d":0.2822,"v2_threshold":0.30,"effect":"zero damage-outside coverage reasons on saved c7 att14 snapshot"},"coarse_ahead_17":{"locations":"x0.926-0.952,y0.60-0.67; central-hole rim distances 0.178-0.202mm (not inside 0.03mm hole clearance)","root_cause":"receiving corridor front_x+max_ahead(0.085/0.09)=~0.86 clipped the re-nucleated right component (tip jumped to x0.9259), and max enlargements3 (radius16*l0=.12 from donor tip) could not reach x0.952; receiver level/iteration not primary blocker","v2_fix":"full_plate corridor mode; path_ahead max_ahead=28*l0, max_tip_jump=24*l0; max_coarse_ahead_enlargements=6 => 28*l0 composite envelope covers every allowed re-nucleated tip+4*l0 ahead; receiver base 8/8 preserved"},"path_tip_regression":{"observed":"accepted c6 checkpoint donor tip 0.773245 (max-x right component) vs c7 attempt closest-hole tip 0.590812 -> -0.182433mm false regression; c7 final snapshot max-x d>=0.5 tip 0.925883 -> +0.152638mm true forward growth","v2_fix":"path-ahead guard consistently uses max-x d>=0.5 tip across all components; row stores tip_max_x_mm"},"tests_added_before_fix":"tests/test_v2_aligned_d030.py; pre-fix 2 failed (coarse envelope test, path tip test) + 2 threshold tests passed; post-fix 4/4 pass"},"corrected_submission":{"new_pbs":"1431837.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R9","framework_version":"CONSOLIDATED_GUARD_RECEIVER_V2_ALIGNED_D030","config_path":"results/validation/adaptive_increment_controller_v1/autonomous_driver_configs/case2_consolidated_v2_d030_v33.json","config_sha256":"89A93DD4BB13065CFBEF6F877645523C9F12C5216809FED9EB77B067C04DB8F8","resume_cycle":6,"checkpoint_assertion":"PASS offline", "datacheck":"PASS_BOTH","state":"R longq"}}
(OUT/"C2_R8_HARVEST_20261228.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"peak":peak,"final":term,"crack":crack,"guard":{k:v for k,v in guard.items() if k!="rejections"},"elements":metrics["elements"],"cost":{k:v for k,v in metrics["cost"].items() if k!="recorded_totals"},"images":metrics["images"]},indent=2)[:4500])
