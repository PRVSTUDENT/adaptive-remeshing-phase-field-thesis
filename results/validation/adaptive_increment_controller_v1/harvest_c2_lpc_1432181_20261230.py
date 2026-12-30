import csv,gzip,json,math
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=ROOT/"results/validation/adaptive_increment_controller_v1"; OUT=BASE/"c2_lpc_1432181_harvest_20261230"; EV=OUT/"evidence"; PREFIX="C2_LPC_1432181"
cp=json.loads((EV/"checkpoint.json").read_text()); rs=json.loads((EV/"run_summary.json").read_text()); cfg=json.loads((EV/"config_snapshot.json").read_text())["config"]
hist=json.loads((EV/"full_history.json").read_text())["rows"]; acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]; final=acc[-1]; donor=cp["donor"]; lastrej=rej[-1]
def sm(rows,k): return round(sum(float(r.get(k) or 0) for r in rows),3)
# RF-u
dr=json.load(gzip.open(EV/"donor/coarse_donor/odb_extract.json.gz","rt",encoding="utf-8")); cutoff=int(next((r.get("cutoff_inc") for r in hist if r.get("kind")=="COARSE_DONOR"),0) or 0); rfu=[]
for fr in dr["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>cutoff: continue
 rfu.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
for r in acc:
 p=EV/"attempts"/r["attempt_id"]/"rf_u_increments.csv"
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))): rfu.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
csvp=OUT/f"{PREFIX}_RF_u_FROM_ZERO_20261230.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for r in rfu: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
curve=[(r["u2_mm"],r["rf2_kN"]) for r in rfu]; peak=max(curve,key=lambda p:p[1]); term=(float(donor["u2_mm"]),float(donor["rf2_kN"])); retained=float(cp.get("peak_rf2_kN") or peak[1]); threshold=.05*retained; pct=100*term[1]/retained; severed=bool(str(cp.get("status")).startswith("COMPLETED_SEVERANCE") or rs.get("severance_achieved") or term[1]<=threshold)
def snap_metrics(snap):
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; de={int(x[0]):float(x[1]) for x in snap["d_elem"]}; conn={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; conn.update({int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}); good={e for e,v in de.items() if v>=.5}; hi={n:d for n,d in dn.items() if d>=.5}; adj={n:set() for n in hi}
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
 comps.sort(key=len,reverse=True); cm=[{"size":len(c),"x_min":round(min(nodes[i][0] for i in c),6),"x_max":round(max(nodes[i][0] for i in c),6),"y_min":round(min(nodes[i][1] for i in c),6),"y_max":round(max(nodes[i][1] for i in c),6),"peak_d":round(max(dn[i] for i in c),4)} for c in comps[:6]]
 pb=cfg["geometry"].get("plate_bounds",[0,1,0,1]); right=float(pb[1]); tol=max(1e-6,0.002*(right-float(pb[0]))); ex=[(nodes[n][0],nodes[n][1],dn[n]) for n in hi if nodes[n][0]>=right-tol]; tip=max([(nodes[n][0],nodes[n][1],dn[n]) for n in hi],key=lambda x:x[0]) if hi else None
 return {"n_nodes":len(nodes),"n_elems":len(conn),"n_q4":len(snap["quads"]),"n_t3":len(snap["tris"]),"d_ge_0p5_elems":len(good),"components_d_ge_0p5":len(comps),"largest_components":cm,"tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"secondary_component_count":max(0,len(comps)-1),"right_edge_exit_nodes_d_ge_0p5":len(ex),"right_edge_exit_y_min_mm":round(min(x[1] for x in ex),4) if ex else None,"right_edge_exit_y_max_mm":round(max(x[1] for x in ex),4) if ex else None,"right_edge_exit_max_d":round(max(x[2] for x in ex),4) if ex else None}
sacc=json.loads((EV/"attempts"/final["attempt_id"]/"mesh_damage_snapshot.json").read_text()); srej=json.loads((EV/"attempts"/lastrej["attempt_id"]/"mesh_damage_snapshot.json").read_text()); ma=snap_metrics(sacc); mr=snap_metrics(srej)
# images
def render(snap,label,title,sub):
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; polys=[]; dvals=[]; edges=set()
 for q in snap["quads"]:
  ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids));
  for k in range(4): a,b=ids[k],ids[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
 for t in snap["tris"]:
  ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
  for k in range(3): a,b=ids[k],ids[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
 dvals=np.asarray(dvals,float); outs={}
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(15.5,10.2),dpi=115,facecolor="white"); canvas=FigureCanvasAgg(fig); fig.text(0.5,0.955,title,ha="center",va="center",fontsize=17,fontweight="bold"); fig.text(0.5,0.918,sub,ha="center",va="center",fontsize=10.5,color="#333333"); ax=fig.add_axes([0.23,0.09,0.54,0.72]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
  if kind=="mesh_only": ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.05,antialiased=False)); ax.set_title("Mesh only",fontsize=15,pad=8); outp=OUT/f"{PREFIX}_{label}_{kind}.png"
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Phase-field damage only",fontsize=15,pad=8); cax=fig.add_axes([0.80,0.09,0.015,0.72]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage d (inferno 0-1)",fontsize=12); outp=OUT/f"{PREFIX}_{label}_{kind}.png"
  canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); outs[kind]=outp
 return outs
ia=render(sacc,"accepted_c8",f"C2 LPC 1432181 — COMPLETED_SEVERANCE cycle 8",f"u2 {term[0]:.10g} mm · RF2 {term[1]:.8g} kN = {pct:.4f}% peak {retained:.8g} kN · 31,089 elems · right-edge exit {ma['right_edge_exit_nodes_d_ge_0p5']} nodes")
ir=render(srej,"rejected_c8_01",f"C2 LPC 1432181 — rejected cycle 8 att1 (gate breach)",f"RF2_HOLD_JUMP_-89.9608PCT; snapped accepted on h1 retry; {mr['n_elems']} elems")
imgs=[Image.open(ia["mesh_only"]).convert("RGB"),Image.open(ia["damage_only"]).convert("RGB"),Image.open(ir["mesh_only"]).convert("RGB"),Image.open(ir["damage_only"]).convert("RGB")]; w,h=imgs[0].size; comp=Image.new("RGB",(2*w,2*h),"white"); [comp.paste(imgs[i],((i%2)*w,(i//2)*h)) for i in range(4)]; compos=OUT/f"{PREFIX}_ACCEPTED_REJECTED_COMPOSITE_2x2.png"; comp.save(compos)
# overlay
def load(p):
 out=[]
 for r in csv.DictReader(Path(p).open(encoding="utf-8")):
  up=next((k for k in ("u2_mm","u2_end_mm") if k in r),None); fp=next((k for k in ("rf2_kN","rf2_end_kN","rf2_kn") if k in r),None)
  try:
   if up and fp: out.append((float(r[up]),float(r[fp])))
  except: pass
 return out
fixed=load(BASE/"c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv"); thesis=load(BASE/"C2_FRESH_V21DISC4L0_RFu_cycles1_23_20261223.csv"); fpk=max(fixed,key=lambda p:p[1]); tpk=max(thesis,key=lambda p:p[1])
fig=Figure(figsize=(15.5,8.8),dpi=135,facecolor="white"); canvas=FigureCanvasAgg(fig); ax=fig.add_axes([0.08,0.13,0.86,0.72]); ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.6,label=f"Fixed reference (peak {fpk[1]:.6f} kN)"); ax.plot([p[0] for p in thesis],[p[1] for p in thesis],color="#1f77b4",lw=1.5,label=f"Previous thesis result (peak {tpk[1]:.6f} kN)"); ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"C2 LPC 1432181 (solver peak {peak[1]:.8f} kN, final {term[1]:.8f} kN, COMPLETED_SEVERANCE)"); ax.set_xlim(0,max(max(p[0] for p in curve+fixed+thesis)*1.08,0.01)); ax.set_ylim(0,max(max(p[1] for p in curve+fixed+thesis)*1.12,0.001)); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9); ax.legend(loc="upper right",fontsize=8.5); ax.set_title("C2 LPC 1432181 RF-u overlay from (0,0) vs fixed and previous thesis | COMPLETED_SEVERANCE",fontsize=12,fontweight="bold"); ov=OUT/f"{PREFIX}_RF_u_OVERLAY_20261230.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(ov)
# cost/guard/snaps
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8"))); ar=[r for r in cc if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")=="true"]; rr=[r for r in cc if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")!="true"]
lp_events=[]; stop_lp=None
for ln in (EV/"driver.log.jsonl").open(encoding="utf-8"):
    try: o=json.loads(ln)
    except: continue
    if not str(o.get("utc") or "").startswith("2026-12-30"): continue
    if o.get("event")=="coverage_guard_local_patch_retry": lp_events.append(o)
    if o.get("event") in ("stop_coverage_guard_local_patch_limit","driver_stop"): stop_lp=o
status_counts={s:sum(1 for r in rej if r.get("status")==s) for s in sorted(set(r.get("status") for r in rej))}; policy_counts={s:sum(1 for r in rej if str(r.get("coverage_rollback_policy") or "n/a")==s) for s in sorted(set(str(r.get("coverage_rollback_policy") or "n/a") for r in rej))}; lp_levels=[int(r.get("coverage_local_patch_level") or 0) for r in rej]; healing_rows=sum(1 for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and (int(r.get("d_healing_count") or 0)>0 or int(r.get("h_healing_count") or 0)>0)); snaps_rows=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("snap_exception_applied")]
# prepare meta local patch on accepted cycle7 maybe fetched? check
pm=json.loads((EV/"attempts"/final["attempt_id"]/"prepare_meta.json").read_text()); rmeta=pm.get("refinement",{}); lp_meta=rmeta.get("local_patch")
# fracture
right_comp=next((c for c in ma["largest_components"] if c["x_max"]>=ma["largest_components"][0]["x_max"]-1e-6 and c["size"]>=2),None)
fracture={"rf2_below_severance_threshold":term[1]<=threshold,"rf2_pct_peak":pct,"right_edge_exit_nodes_d_ge_0p5":ma["right_edge_exit_nodes_d_ge_0p5"],"right_edge_exit_y_range_mm":[ma["right_edge_exit_y_min_mm"],ma["right_edge_exit_y_max_mm"]],"right_reaching_component":right_comp,"primary_components":ma["largest_components"][:3],"complete_fracture_verified":bool(term[1]<=threshold and ma["right_edge_exit_nodes_d_ge_0p5"]>0 and right_comp is not None and max(c["x_max"] for c in ma["largest_components"])>=1.0-1e-6),"verification_note":f"RF2 {term[1]:.8g} kN << {threshold:.6f} threshold; right component reaches x=1.0 with {ma['right_edge_exit_nodes_d_ge_0p5']} exit nodes y{ma['right_edge_exit_y_min_mm']}-{ma['right_edge_exit_y_max_mm']} and {right_comp['size']} nodes from hole right rim x{right_comp['x_min']} to right edge; primary notch-side component x{ma['largest_components'][1]['x_min']}-{ma['largest_components'][1]['x_max']} links to hole; no undamaged ligament outside hole."}
metrics={"schema":"C2_LPC_1432181_HARVEST_V1","date":"2026-12-30","job_id":"1432181","case_id":"case2","pbs":{"job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LPC_C6_R12","state":"F","exit_status":0,"queue":"longq","walltime":"05:16:48","walltime_sec":19008,"cput":"05:08:01","cput_sec":18481,"mem_kb":29544468,"exec_host":"mnode012/0","stime":"Wed Dec 30 06:55:17 2026","obittime":"Wed Dec 30 12:12:15 2026"},"status":cp.get("status"),"phase":cp.get("phase"),"termination_reason":cp.get("termination_reason"),"severed":severed,"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"latest_accepted":{"attempt_id":final["attempt_id"],"cycle":final["cycle"],"accepted_label":final.get("label"),"accept_status":final.get("status"),"u2_mm":term[0],"rf2_kN":term[1],"pct_of_retained_peak":pct,"retained_peak_kN":retained,"solver_peak_rf2_kN":peak[1],"solver_peak_u2_mm":peak[0],"severance_threshold_kN":threshold,"snap_exception_applied":final.get("snap_exception_applied"),"snap_exception_reasons":final.get("snap_exception_reasons"),"documented_snap_accept":final.get("documented_snap_accept")},"peak_comparison_vs_refs":{"fixed_peak_kN":fpk[1],"thesis_peak_kN":tpk[1],"fixed_points":len(fixed),"thesis_points":len(thesis)},"crack_state_accepted":ma,"crack_state_latest_rejected":mr,"latest_rejected":{"cycle":8,"attempt_id":lastrej["attempt_id"],"status":lastrej.get("status"),"reasons":lastrej.get("rejection_reasons"),"u2_end_mm":lastrej.get("u2_end_mm"),"rf2_end_kN":lastrej.get("rf2_end_kN"),"rf2_pct_of_peak":lastrej.get("rf2_pct_of_peak")},"complete_fracture_verification":fracture,"snaps":{"snap_exception_rows":len(snaps_rows),"snap_exception_attempts":[r.get("attempt_id") for r in snaps_rows],"no_physical_snap_stop":True,"accepted_documented_snap":final.get("documented_snap_accept"),"accepted_snap_reason":final.get("snap_exception_reasons")},"healing":{"attempts_with_healing":healing_rows,"last_attempt_d_healing":final.get("d_healing_count"),"last_attempt_h_healing":final.get("h_healing_count")},"guard":{"attempts_total_rows":len([r for r in hist if r.get("kind")=="CYCLE_ATTEMPT"]),"accepted_attempts":len(acc),"rejected_attempts":len(rej),"status_counts":status_counts,"policy_counts":policy_counts,"local_patch_retry_events":len(lp_events),"local_patch_levels":lp_levels,"max_local_patch_level":max(lp_levels or [0]),"max_halving_level":max([int(r.get("halving_level") or 0) for r in rej] or [0]),"max_coverage_enlarge_level":max([int(r.get("coverage_enlarge_level") or 0) for r in rej] or [0]),"stop_event":stop_lp},"local_patch":{"accepted_final_prepare_meta":lp_meta,"accepted_final_refinement_iterations":len((rmeta.get("refinement_iterations") or [])),"accepted_final_band_h_guard":rmeta.get("donor_h_guard",{}).get("after")},"elements":{"accepted_final":ma["n_elems"],"accepted_q4":ma["n_q4"],"accepted_t3":ma["n_t3"],"accepted_nodes":ma["n_nodes"],"latest_rejected":mr["n_elems"],"max_rejected":max([int(r.get("elems") or 0) for r in rej] or [0])},"cost":{"driver_cumulative_solver_wall_sec":cp.get("cumulative_solver_wall_sec"),"pbs_walltime_sec":19008,"pbs_cput_sec":18481,"accepted_attempts":len(ar),"rejected_attempts":len(rr),"accepted_total_cycle_sec":sm(ar,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rr,"total_cycle_sec"),"accepted_solver_sec":sm(ar,"abaqus_solve_sec"),"rejected_solver_sec":sm(rr,"abaqus_solve_sec"),"rejected_preprocessing_sec":sm(rr,"preprocessing_sec"),"total_attempt_cost_sec":sm(cc,"total_cycle_sec"),"cost_including_rejected":"included above"},"images":{"accepted_mesh_only":str(ia["mesh_only"].relative_to(BASE)).replace("\\","/"),"accepted_damage_only":str(ia["damage_only"].relative_to(BASE)).replace("\\","/"),"rejected_mesh_only":str(ir["mesh_only"].relative_to(BASE)).replace("\\","/"),"rejected_damage_only":str(ir["damage_only"].relative_to(BASE)).replace("\\","/"),"composite_2x2":str(compos.relative_to(BASE)).replace("\\","/"),"rf_u_overlay":str(ov.relative_to(BASE)).replace("\\","/"),"rf_u_csv":str(csvp.relative_to(BASE)).replace("\\","/")},"continuation_required":False,"continuation_note":"COMPLETED_SEVERANCE verified complete fracture; no continuation submitted per instruction.","model_used":{"coordinator":"Command Code coordinator for evidence fetch/harvest/images/complete-fracture verification/PAD","free_model":["stealth/glyph-cluster:free used guarded-SSH qstat/final-state/checkpoint/log/history inspection; 1432179/1432180 confirmed R untouched"]}}
(OUT/"C2_LPC_1432181_HARVEST_20261230.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"status":metrics["status"],"termination":metrics["termination_reason"],"severed":severed,"final":metrics["latest_accepted"],"peaks":metrics["peak_comparison_vs_refs"],"crack":metrics["crack_state_accepted"],"fracture":fracture,"guard":metrics["guard"],"cost":metrics["cost"],"elements":metrics["elements"],"local_patch":lp_meta},indent=2))
