import csv,gzip,json,math
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; OUT=HERE/"c2_pb_c7_r2_1431902_harvest_20261229"; EV=OUT/"evidence"
cp=json.loads((EV/"checkpoint.json").read_text()); rs=json.loads((EV/"run_summary.json").read_text()); hist=json.loads((EV/"full_history.json").read_text())["rows"]
acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
final=acc[-1]; donor=cp["donor"]; lastrej=rej[-1]
dr=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8")); coarse=next(r for r in hist if r.get("kind")=="COARSE_DONOR"); cutoff=int(coarse.get("cutoff_inc") or 0)
rows=[]
for fr in dr["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 p=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))): rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/"C2_PB_C7_R2_1431902_RF_u_FROM_ZERO_20261229.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rows]; peak=max(curve,key=lambda p:p[1]); term=(float(donor["u2_mm"]),float(donor["rf2_kN"]))
prevp=HERE/"c2_r9_1431837_harvest_20261229/C2_V21DISC6L0_R9_FINAL_RF_u_FROM_ZERO_20261229.csv"; prev=[(float(x["u2_mm"]),float(x["rf2_kN"])) for x in csv.DictReader(prevp.open(encoding="utf-8"))]; ppk=max(prev,key=lambda p:p[1])
def crack(snap):
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; de={int(x[0]):float(x[1]) for x in snap["d_elem"]}; conn={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; conn.update({int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}); good={e for e,v in de.items() if v>=.5}; hi={n:d for n,d in dn.items() if d>=.5}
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
 comps.sort(key=len,reverse=True); cm=[{"size":len(c),"x_max":round(max(nodes[i][0] for i in c),6),"x_min":round(min(nodes[i][0] for i in c),6),"y_min":round(min(nodes[i][1] for i in c),6),"y_max":round(max(nodes[i][1] for i in c),6),"peak_d":round(max(dn[i] for i in c),4)} for c in comps[:5]]
 ex=[(nodes[n][0],nodes[n][1],dn[n]) for n in hi if nodes[n][0]>=.995]; tip=max([(nodes[n][0],nodes[n][1],dn[n]) for n in hi],key=lambda x:x[0]) if hi else None
 return {"n_nodes":len(nodes),"n_elems":len(conn),"d_ge_0p5_elems":len(good),"components_d_ge_0p5":len(comps),"largest_components":cm,"tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"right_edge_exit_nodes_d_ge_0p5":len(ex),"right_edge_exit_max_d":round(max([x[2] for x in ex]),4) if ex else None}
sacc=json.loads((EV/"attempts"/final["attempt_id"]/"mesh_damage_snapshot.json").read_text()); srej=json.loads((EV/"attempts"/lastrej["attempt_id"]/"mesh_damage_snapshot.json").read_text())
def render(snap,prefix,title,sub):
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; polys=[]; dvals=[]; edges=set()
 for q in snap["quads"]:
  ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for k in range(4): a,b=ids[k],ids[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
 for t in snap["tris"]:
  ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for k in range(3): a,b=ids[k],ids[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
 dvals=np.asarray(dvals,float)
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(15.5,10.2),dpi=120,facecolor="white"); canvas=FigureCanvasAgg(fig)
  fig.text(0.5,0.955,title,ha="center",va="center",fontsize=18,fontweight="bold")
  fig.text(0.5,0.918,sub,ha="center",va="center",fontsize=10.5,color="#333333")
  ax=fig.add_axes([0.26,0.09,0.48,0.72]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.05,antialiased=False)); ax.set_title("Mesh only",fontsize=16,pad=10); outp=OUT/f"{prefix}_{kind}.png"
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Phase-field damage only",fontsize=16,pad=10); cax=fig.add_axes([0.77,0.09,0.015,0.72]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d (inferno 0-1)",fontsize=12); outp=OUT/f"{prefix}_{kind}.png"
  canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); return_imgs=outp
 return
render(sacc,"C2_PB_C7_R2_1431902_accepted_c7","Fresh Case 2 PB 1431902 — final accepted cycle 7","u2 0.0078651429 mm · RF2 0.32676534 kN = 62.78% peak 0.52045853 kN · NOT severed · 25,985 elems")
render(srej,"C2_PB_C7_R2_1431902_rejected_c8_att11","Case 2 PB 1431902 — rejected cycle 8 att11 h10 (coverage guard limit terminal)","3 damage nodes outside refined maxd 0.4725 · tip within 2l0 coarse boundary 0.010 mm (1.333 l0) · halving 10/10, enlarge 0")
fig=Figure(figsize=(15.5,8.8),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig); ax=fig.add_axes([0.08,0.12,0.86,0.72])
ax.plot([p[0] for p in prev],[p[1] for p in prev],color="#1f77b4",lw=1.6,label=f"Previous Case2 PB R9 1431837 (peak {ppk[1]:.8f} kN, final {prev[-1][1]:.8f} kN)")
ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Fresh Case2 PB 1431902 (solver peak {peak[1]:.8f} kN, final accepted {term[1]:.8f} kN)")
ax.set_xlim(0,max(0.0095,max(p[0] for p in curve)*1.08)); ax.set_ylim(0,max(p[1] for p in curve)*1.10); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9); ax.legend(loc="upper right",fontsize=8.5)
ax.set_title("Fresh Case 2 PB 1431902 RF-u overlay from (0,0): previous PB R9 and current accepted cycles 1-7",fontsize=14,fontweight="bold")
overlay=OUT/"C2_PB_C7_R2_1431902_RF_u_OVERLAY_20261229.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(overlay)
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
def sm(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
rejrows=[r for r in cc if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")!="true"]; accrows=[r for r in cc if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")=="true"]
status_counts={s:sum(1 for r in rej if r.get("status")==s) for s in sorted(set(r.get("status") for r in rej))}
policy_counts={s:sum(1 for r in rej if r.get("coverage_rollback_policy")==s) for s in sorted(set(str(r.get("coverage_rollback_policy")) for r in rej))}
r8=[r for r in rej if int(r.get("cycle") or 0)==8]
reason_counts={}
for r in r8:
 rsstr=r.get("rejection_reasons") or r.get("rejection_reason") or ""
 for tok in str(rsstr).split(";"):
  key=tok.split("_MAXD")[0] if "_MAXD" in tok else (tok.split("_0.")[0] if "_0." in tok else tok)
  if tok.strip(): reason_counts[key]=reason_counts.get(key,0)+1
peak_solver={"rf2_kN":peak[1],"u2_mm":peak[0]}; threshold=0.05*float(cp.get("peak_rf2_kN") or 0.52045853)
metrics={"schema":"C2_PB_C7_R2_1431902_HARVEST_V1","date":"2026-12-29","case_id":"case2","job":{"pbs_id":"1431902.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_PB_C7_R2","queue":"longq","state":"F","exit_status":0,"elapsed":"06:39:51","cput":"06:32:41","mem_kb":26790280,"exec_host":"mnode005/0","started":"Tue Dec 29 10:42:29 2026","obittime":"Tue Dec 29 17:22:28 2026","terminal_type":"terminated before walltime; coverage guard limit preserve-for-review, not PBS failure"},"status":"STOPPED_COVERAGE_GUARD_LIMIT","termination_reason":cp.get("termination_reason"),"severed":False,"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"terminal_cycle":int(cp.get("current_cycle") or 0),"terminal_attempt":cp.get("attempt_index"),"terminal_halving_level":cp.get("halving_level"),"terminal_coverage_enlarge_level":cp.get("coverage_enlarge_level"),"peak":{"solver_increment_rf2_kN":peak_solver["rf2_kN"],"solver_u2_mm":peak_solver["u2_mm"],"retained_peak_rf2_kN":cp.get("peak_rf2_kN")},"final_accepted":{"u2_mm":term[0],"rf2_kN":term[1],"pct_retained_peak":100*term[1]/float(cp.get("peak_rf2_kN")),"pct_solver_peak":100*term[1]/peak_solver["rf2_kN"],"severance_threshold_kN":threshold,"severed":False,"snapshots":{"mesh_only":f"{OUT.name}/C2_PB_C7_R2_1431902_accepted_c7_mesh_only.png","damage_only":f"{OUT.name}/C2_PB_C7_R2_1431902_accepted_c7_damage_only.png"}},"crack_state_accepted":crack(sacc),"crack_state_latest_rejected":crack(srej),"failure":{"cycle":8,"attempt_id":lastrej.get("attempt_id"),"status":lastrej.get("status"),"halving_level":lastrej.get("halving_level"),"coverage_enlarge_level":lastrej.get("coverage_enlarge_level"),"rejection_reasons":[x for x in str(lastrej.get("rejection_reasons") or "").split(";") if x],"coverage_rollback_policy":lastrej.get("coverage_rollback_policy"),"cycle8_attempts":len(r8),"cycle8_rejected":sum(1 for r in r8 if not r.get("accepted")),"cycle8_reason_counts":reason_counts,"cycle8_rollback_policies":[r.get("coverage_rollback_policy") for r in r8],"max_halvings_used":max(int(r.get("halving_level") or 0) for r in r8),"max_coverage_halvings":10,"max_enlarge_level":max(int(r.get("coverage_enlarge_level") or 0) for r in r8),"coverage_guard_metrics":lastrej.get("coverage_guard"),"failure_snapshot":{"mesh_only":f"{OUT.name}/C2_PB_C7_R2_1431902_rejected_c8_att11_mesh_only.png","damage_only":f"{OUT.name}/C2_PB_C7_R2_1431902_rejected_c8_att11_damage_only.png"},"root_cause":"Spatial coverage violation (damage nodes outside refined and tip-too-near-coarse-boundary) received guard_half_advance on every rejection because no coarse-ahead reason was present; halving advance alone cannot change spatial mesh domain coverage, so identical spatial reasons persisted att6-att11 to halving cap10.","healing":{"history_healing_rows":sum(1 for r in hist if int(r.get("d_healing_count") or 0)>0 or int(r.get("h_healing_count") or 0)>0),"last_attempt_d_healing_count":lastrej.get("d_healing_count"),"last_attempt_h_healing_count":lastrej.get("h_healing_count"),"rejected_any_healing":bool(any((int(r.get("d_healing_count") or 0)>0 or int(r.get("h_healing_count") or 0)>0) for r in rej)),"policy":"healing fail-closed, no local patch"}},"guard":{"attempts_total_history":sum(1 for r in hist if r.get("kind")=="CYCLE_ATTEMPT"),"accepted":len(acc),"rejected_total":len(rej),"status_counts":status_counts,"coverage_rollback_policy_counts":policy_counts,"max_halving_level_history":max(int(r.get("halving_level") or 0) for r in rej),"max_enlarge_level_history":max(int(r.get("coverage_enlarge_level") or 0) for r in rej),"all_cycles_rejected_by_cycle":{str(c):sum(1 for r in rej if int(r.get("cycle") or 0)==c) for c in sorted(set(int(r.get("cycle") or 0) for r in rej))},"last_cycle_rejection_reason_counts":reason_counts},"elements":{"accepted_c7":crack(sacc)["n_elems"],"latest_rejected_c8_att11":crack(srej)["n_elems"]},"cost":{"driver_cumulative_solver_wall_sec":cp.get("cumulative_solver_wall_sec"),"pbs_walltime_sec":23991,"pbs_cput_sec":23561,"accepted_attempts":len(accrows),"rejected_attempts":len(rejrows),"accepted_total_cycle_sec":sm(accrows,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rejrows,"total_cycle_sec"),"accepted_solver_sec":sm(accrows,"abaqus_solve_sec"),"rejected_solver_sec":sm(rejrows,"abaqus_solve_sec"),"rejected_preprocessing_sec":sm(rejrows,"preprocessing_sec"),"total_attempt_cost_sec":sm(cc,"total_cycle_sec"),"cost_including_rejected":"included above; 18 rejected attempts incl 6 cycle8 spatial halving retries"},"rf_u":{"csv":f"{OUT.name}/C2_PB_C7_R2_1431902_RF_u_FROM_ZERO_20261229.csv","rows":len(rows),"overlay":f"{OUT.name}/C2_PB_C7_R2_1431902_RF_u_OVERLAY_20261229.png"},"remedy_tests":{"saved_snapshot_regression":"test_guard_remedy_local_patch_invariants_v1.py::test_01_spatial_damage_never_halving_only_and_local_patch_changes_mesh","property_tests":"test_guard_remedy_local_patch_invariants_v1.py (5/5 pass after fix; fail-before confirmed TypeError/old policy)","local_patch_config":"case2_consolidated_v2_d030_lp_c7.json","new_package":"P1_case2_singlejob_v2d030_lp_c7_r3_lq64_entryq"},"model_used":{"routine_polling":"stealth/glyph-cluster:free using .agents/scripts/Invoke-GuardedSsh.ps1","coordinator":"current session coordinator","free_model_used":["stealth/glyph-cluster:free"]}}
(OUT/"C2_PB_C7_R2_1431902_HARVEST_20261229.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"status":metrics["status"],"termination":metrics["termination_reason"],"last_accepted_cycle":metrics["last_accepted_cycle"],"terminal_attempt":lastrej.get("attempt_id"),"final":metrics["final_accepted"],"crack_accepted":metrics["crack_state_accepted"],"crack_rejected":metrics["crack_state_latest_rejected"],"guard":metrics["guard"],"cost":metrics["cost"]},indent=2)[:5000])
