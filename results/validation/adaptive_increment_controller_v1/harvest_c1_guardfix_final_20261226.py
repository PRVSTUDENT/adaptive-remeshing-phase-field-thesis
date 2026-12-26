#!/usr/bin/env python3
"""Final harvest Case 1 guard-fix continuation 1431562."""
from __future__ import annotations
import csv,gzip,hashlib,json,math,re
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
import matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1")
HERE=ROOT/"results/validation/adaptive_increment_controller_v1"
OUT=HERE/"c1_guardfix_final_harvest_20261226"
EV=OUT/"evidence"
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
# load history and cost
rows=json.loads((EV/"full_history.json").read_text())["rows"]
acc=sorted([r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"]))
rej=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
summary=json.loads((EV/"run_summary.json").read_text())
cp=json.loads((EV/"checkpoint.json").read_text())
# donor + accepted RF-u curve
donor_rows=list(csv.DictReader((HERE/"C1_COARSE_DONOR_RF_u_FROM_ZERO_20261225.csv").open(encoding="utf-8")))
curve=[]; csv_rows=[]
for r in donor_rows:
 u=float(r["u2_mm"]); f=float(r["rf2_kN"]); curve.append((u,f))
 csv_rows.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":int(r["increment"]),"increment":int(r["increment"]),"u2_mm":u,"rf2_kN":f})
for r in acc:
 cyc=int(r["cycle"]); aid=r["attempt_id"]
 if cyc<=11:
  u=float(r["u2_end_mm"]); f=float(r["rf2_end_kN"]); curve.append((u,f))
  csv_rows.append({"source":"INHERITED_ACCEPTED_ENDPOINT","cycle":cyc,"attempt_id":aid,"step":"","increment":"","u2_mm":u,"rf2_kN":f})
 else:
  p=EV/"attempts"/aid/"rf_u_increments.csv"
  assert p.is_file(),p
  inc=list(csv.DictReader(p.open(encoding="utf-8")))
  for x in sorted(inc,key=lambda z:(int(z["step"]),int(z["increment"]))):
   u=float(x["u2_mm"]); f=float(x["rf2_kN"]); curve.append((u,f))
   csv_rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":cyc,"attempt_id":aid,"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":u,"rf2_kN":f})
peak=max(curve,key=lambda p:p[1]); terminal=curve[-1]
assert abs(terminal[1]-0.44558794)<1e-8 and abs(terminal[0]-0.007125)<1e-12
# fixed and original incremental curves
fixed_pts=[(float(r["u2_mm"]),float(r["rf2_kn"])) for r in csv.DictReader((EV/"normal_case1_1430160_rf_u.csv").open(encoding="utf-8"))]
fixed_peak=max(fixed_pts,key=lambda p:p[1])
orig_hist=json.loads((HERE/"autonomous_driver_v1_evidence/case1_real_v21disc4l0/full_history.json").read_text())["rows"]
orig_acc=sorted([r for r in orig_hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"]))
orig_pts=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in donor_rows]+[(float(r["u2_end_mm"]),float(r["rf2_end_kN"])) for r in orig_acc]
orig_peak=max(orig_pts,key=lambda p:p[1])
# write CSV
csvp=OUT/"C1_V21DISC4L0_FINAL_RF_u_FROM_ZERO_20261226.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for x in csv_rows: w.writerow([x["source"],x["cycle"],x["attempt_id"],x["step"],x["increment"],f"{x['u2_mm']:.12g}",f"{x['rf2_kN']:.12g}"])
# render final snapshot
snap=json.loads((EV/"attempts/cycle24_att03_h1_r5/mesh_damage_snapshot.json").read_text())
nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}
dn={int(x[0]):float(x[1]) for x in snap["d_node"]} if "d_node" in snap else {}
polys=[];dvals=[];edges=set();allconn={}
for q in snap["quads"]:
 eid=int(q[0]); ids=[int(x) for x in q[1:]]; allconn[eid]=ids; polys.append([nodes[i] for i in ids])
 dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids) if dn else 0.0)
 for k in range(len(ids)):
  a,b=ids[k],ids[(k+1)%len(ids)]; edges.add((a,b) if a<b else (b,a))
for t in snap["tris"]:
 eid=int(t[0]); ids=[int(x) for x in t[1:]]; allconn[eid]=ids; polys.append([nodes[i] for i in ids])
 dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids) if dn else 0.0)
 for k in range(len(ids)):
  a,b=ids[k],ids[(k+1)%len(ids)]; edges.add((a,b) if a<b else (b,a))
assert len(polys)==13450,len(polys)
dvals=np.asarray(dvals,float)
imgpaths={}
for kind in ("mesh_only","damage_only"):
 fig=Figure(figsize=(19.2,10.8),dpi=100,facecolor="white"); canvas=FigureCanvasAgg(fig)
 fig.text(0.5,0.955,"Case 1 guard-fixed autodrive 1431562 — final accepted state (cycle 24)",ha="center",va="center",fontsize=24,fontweight="bold")
 fig.text(0.5,0.912,"Stopped cycle 25 coverage guard limit · u2 0.007125 mm · RF2 0.44558794 kN · 58.1901% of endpoint peak · final tip x=0.782313 mm",ha="center",va="center",fontsize=12.5,color="#333333")
 fig.text(0.5,0.878,"13,450 elements (4,990 Q4 + 8,460 T3) · healing 0/0 · no snap exception · not severed · R=4*l0 disc donor, 1.5e-4 mm transfer interval",ha="center",va="center",fontsize=12.5,color="#333333")
 ax=fig.add_axes([0.36,0.13,0.30,0.65]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box")
 ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.set_xticks([0,0.5,1]); ax.set_yticks([0,0.5,1]); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.12,antialiased=False))
  ax.set_title("Final adaptive mesh — mesh only",fontsize=17,pad=10); outp=OUT/"C1_FINAL_cycle24_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False)
  ax.add_collection(pc); ax.set_title("Final phase-field damage — damage only",fontsize=17,pad=10)
  cax=fig.add_axes([0.69,0.13,0.015,0.65]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d",fontsize=12)
  outp=OUT/"C1_FINAL_cycle24_damage_only.png"
 canvas.draw(); arr=np.asarray(canvas.buffer_rgba())[:,:,:3]; assert arr.shape==(1080,1920,3); Image.fromarray(arr).save(outp); imgpaths[kind]=outp
# overlay 2 panels
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def plot_ax(ax,zoom=False):
 ax.plot([p[0] for p in fixed_pts],[p[1] for p in fixed_pts],color="#111111",lw=1.7,label="Fixed mesh 1430160 (peak 0.793233 kN, severed 0.247% peak)")
 ax.plot([p[0] for p in orig_pts],[p[1] for p in orig_pts],color="#1f77b4",lw=1.5,label="Previous thesis incremental 1431138 (peak 0.753083 kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label="Case 1 guard-fixed 1431562 (peak 0.775 kN solver / 0.7657 gate, stop 0.4456 kN)")
 if zoom: ax.set_xlim(0,0.0075); ax.set_ylim(0,0.86)
 else: ax.set_xlim(0,0.010); ax.set_ylim(0,0.86)
 ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11)
 ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.tick_params(labelsize=9)
 for sp in ax.spines.values(): sp.set_linewidth(.9)
ax1=fig.add_axes([0.07,0.55,0.90,0.36]); plot_ax(ax1,False); ax1.set_title("Full displacement range",fontsize=11); ax1.legend(loc="upper right",fontsize=7.5,framealpha=0.95)
ax2=fig.add_axes([0.07,0.10,0.90,0.36]); plot_ax(ax2,True); ax2.set_title("Peak/post-peak zoom (u2 <= 0.0075 mm)",fontsize=11); ax2.legend(loc="upper left",fontsize=7.5,framealpha=0.95)
fig.text(0.5,0.965,"Case 1 RF-u overlay from (0,0): fixed mesh, previous thesis incremental and guard-fixed autodrive 1431562",ha="center",va="center",fontsize=14,fontweight="bold")
overlay=OUT/"C1_FINAL_RF_u_OVERLAY_20261226.png"; canvas.draw(); arr=np.asarray(canvas.buffer_rgba())[:,:,:3]; Image.fromarray(arr).save(overlay)
# metrics
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
new=[r for r in cc if r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)>=17]
old=[r for r in cc if r not in new]
def sums(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
by_cycle=defaultdict(lambda:{"rejections":0,"halve":0,"enlarge":0,"levels":[]})
for r in rej:
 c=int(r["cycle"]); e=by_cycle[c]; e["rejections"]+=1; e["levels"].append(int(r["halving_level"]))
 if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry": e["enlarge"]+=1
 else: e["halve"]+=1
for c,e in by_cycle.items():
 e["halving_level_min"]=min(e["levels"]); e["halving_level_max"]=max(e["levels"])
 e["accepted_attempt"]=next((r["attempt_id"] for r in acc if int(r["cycle"])==c),None)
# crack/path metrics final snapshot
hi=[(nodes[n][0],nodes[n][1],n,dn.get(n,0)) for n in nodes if dn.get(n,0)>=0.5]
tip=max(hi,key=lambda p:p[0]) if hi else None
metrics={
 "schema":"C1_GUARDFIX_FINAL_HARVEST_V1","date":"2026-12-26","case_id":"case1",
 "pbs":{"job_id":"1431562.mmaster02","job_name":"PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX","queue":"mediumq","state":"F","exit_status":0,
        "walltime":"03:14:01","walltime_sec":11641,"user_reported_elapsed_sec":11638,"cput":"03:10:31","exec_host":"mnode005/1","qtime":"2026-12-26 12:01:10 local","stime":"2026-12-26 12:01:16 local"},
 "status":summary["status"],"termination_reason":summary["termination_reason"],"phase":summary["phase"],
 "complete_fracture_reached":False,"severed":False,"severance_threshold_kN":summary["severance_threshold_kN"],
 "last_accepted_cycle":24,"last_accepted_attempt":acc[-1]["attempt_id"],"last_accepted_status":acc[-1]["status"],
 "final_u2_mm":terminal[0],"final_rf2_kN":terminal[1],"final_rf2_pct_of_gate_peak":summary["final_rf2_pct_of_peak"],
 "final_rf2_pct_of_solver_peak":100.0*terminal[1]/peak[1],
 "peak":{"solver_increment_kN":peak[1],"solver_increment_u2_mm":peak[0],"gate_endpoint_peak_kN":summary["peak_rf2_kN"],
         "fixed_peak_kN":fixed_peak[1],"fixed_peak_u2_mm":fixed_peak[0],
         "solver_delta_vs_fixed_kN":peak[1]-fixed_peak[1],"solver_delta_vs_fixed_pct":100.0*(peak[1]-fixed_peak[1])/fixed_peak[1],
         "gate_delta_vs_fixed_kN":summary["peak_rf2_kN"]-fixed_peak[1],"gate_delta_vs_fixed_pct":100.0*(summary["peak_rf2_kN"]-fixed_peak[1])/fixed_peak[1],
         "original_incremental_peak_kN":orig_peak[1],"orig_delta_vs_fixed_pct":100.0*(orig_peak[1]-fixed_peak[1])/fixed_peak[1],
         "solver_peak_cycle":max((int(x["cycle"]) for x in csv_rows if x["source"]=="ACCEPTED_CYCLE_INCREMENT" and abs(float(x["rf2_kN"])-peak[1])<1e-9),default=12)},
 "accepted_cycles_total_history":24,"accepted_cycles_this_continuation":8,"new_accepted_cycles":[int(r["cycle"]) for r in acc if int(r["cycle"])>=17],
 "rejected_attempts_total_history":27,"rejected_attempts_this_continuation":27,
 "rejected_by_cycle":{str(k):v for k,v in sorted(by_cycle.items())},
 "guard_counts":{"halve_policy_rejections":sum(1 for r in rej if r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),
                 "enlarge_policy_rejections":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),
                 "enlargement_events":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),
                 "enlargement_levels_used":[1],
                 "note":"Cycles 17-24 each: 1 halving h0->h1 then coarse-ahead-only enlarge to level1 accepted at h1; cycle25: 11 halvings h0->h10, no enlargement because job ran pre-combined-rejection guard patch and simultaneous outside-refined damage retained halving."},
 "accepted_cycles":[{"cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"status":r["status"],"u2_end_mm":r["u2_end_mm"],"rf2_end_kN":r["rf2_end_kN"],
                     "rf2_pct_of_peak":r["rf2_pct_of_peak"],"advance_mm":r["advance_mm"],"halving_level":r["halving_level"],
                     "coverage_enlarge_level":r.get("coverage_enlarge_level"),"elems":r["elems"],"q4":r["q4"],"t3":r["t3"],"n_nodes":r["n_nodes"],
                     "d_healing_count":r.get("d_healing_count"),"h_healing_count":r.get("h_healing_count"),"snap_exception_applied":r.get("snap_exception_applied"),
                     "documented_snap_accept":r.get("documented_snap_accept"),"tip_x_mm":r.get("tip_x_mm"),"tip_y_mm":r.get("tip_y_mm")} for r in acc],
 "healing":{"accepted_d_healing_max":max(int(r.get("d_healing_count") or 0) for r in acc),"accepted_h_healing_max":max(int(r.get("h_healing_count") or 0) for r in acc),
            "all_rows_d_healing_max":max(int(r.get("d_healing_count") or 0) for r in rows),"all_rows_h_healing_max":max(int(r.get("h_healing_count") or 0) for r in rows)},
 "snaps":{"snap_exception_applied_count":sum(1 for r in acc if r.get("snap_exception_applied")),"documented_snap_accept_count":sum(1 for r in acc if r.get("documented_snap_accept")),
          "note":"No snap exception or documented snap accept; all c17-c25 rejected attempts evaluated snap ineligible (BREACH_NOT_HOLD_JUMP_ONLY); accepted healing 0/0."},
 "elements":{"accepted_cycle_elems":[int(r["elems"]) for r in acc],"accepted_max":max(int(r["elems"]) for r in acc),"final_cycle24_elems":13450,
             "final_q4":4990,"final_t3":8460,"final_nodes":9358,"all_history_max":max(int(r.get("elems") or 0) for r in rows),
             "cycle12_peak_elems":4307,"cycle17_elems":8084,"cycle24_rejected_cycle25_final_elems":next((int(r.get("elems") or 0) for r in rej if r.get("attempt_id")=="cycle25_att11_h10_r5"),None)},
 "cost":{"pbs_walltime_sec":11641,"pbs_cput_sec":11431,"user_reported_elapsed_sec":11638,
         "continuation_new_cycles17_25":{"attempts":len(new),"accepted":sum(1 for r in new if r.get("accepted")=="true"),"rejected":sum(1 for r in new if r.get("accepted")!="true"),
           "preprocessing_sec":sums(new,"preprocessing_sec"),"solver_sec":sums(new,"abaqus_solve_sec"),"postprocess_sec":sums(new,"postprocess_sec"),
           "total_cycle_sec":sums(new,"total_cycle_sec"),"rejected_total_cycle_sec":sums([r for r in new if r.get("accepted")!="true"],"total_cycle_sec"),
           "rejected_solver_sec":sums([r for r in new if r.get("accepted")!="true"],"abaqus_solve_sec")},
         "earlier_diagnostic_history_before_cycle17":{"rows":len(old),"preprocessing_sec":sums(old,"preprocessing_sec"),"solver_sec":sums(old,"abaqus_solve_sec"),
           "postprocess_sec":sums(old,"postprocess_sec"),"total_cycle_sec":sums(old,"total_cycle_sec"),
           "note":"includes coarse_donor solve and accepted cycles 1-16 diagnostic history"},
         "recorded_history_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},
 "rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(csv_rows),"peak":list(peak),"terminal":list(terminal),
        "mix":"donor 100 increments + inherited endpoints c1-c11 + accepted solver increments c12-c24; accepted curve only (rejected attempts excluded)."},
 "crack_path":{"final_tip_max_x_d_ge_0p5":[tip[0],tip[1]] if tip else None,"accepted_cycle_tips":[[int(r["cycle"]),r.get("tip_x_mm"),r.get("tip_y_mm")] for r in acc],
               "damaged_nodes_d_ge_0p5":len(hi)},
 "images":{"mesh_only":str(imgpaths["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgpaths["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},
 "source_files":{"full_history_sha256":sha(EV/"full_history.json"),"run_summary_sha256":sha(EV/"run_summary.json"),"final_snapshot_sha256":sha(EV/"attempts/cycle24_att03_h1_r5/mesh_damage_snapshot.json")},
 "thesis_case1_result_replaced":False
}
(OUT/"C1_FINAL_HARVEST_20261226.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
md=f"""# Case 1 guard-fixed autodrive 1431562 final harvest

- PBS `1431562.mmaster02` `PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX`: **F, Exit 0**, mediumq, walltime **03:14:01** (qstat 11641 s; reported elapsed 11638 s), cput 03:10:31.
- Stopped **cycle 25** `STOPPED_COVERAGE_GUARD_LIMIT` (`COVERAGE_GUARD_MAX_HALVINGS_10_PRESERVE_FOR_REVIEW`); last accepted **cycle 24** `cycle24_att03_h1_r5`.
- Final `u2=0.007125 mm`, `RF2=0.44558794 kN` = **58.1901%** of gate peak; complete fracture **NO** (threshold 0.038287 kN).
- Solver-increment peak **{peak[1]:.8f} kN** at `u2={peak[0]:.10f} mm`; gate endpoint peak **0.76574477 kN** at 0.005925 mm; fixed 1430160 peak **{fixed_peak[1]:.8f} kN** at {fixed_peak[0]:.10f} mm. Solver peak delta vs fixed **{peak[1]-fixed_peak[1]:+.8f} kN ({100*(peak[1]-fixed_peak[1])/fixed_peak[1]:+.4f}%)**; gate delta {summary['peak_rf2_kN']-fixed_peak[1]:+.8f} kN ({100*(summary['peak_rf2_kN']-fixed_peak[1])/fixed_peak[1]:+.4f}%).
- Accepted cycles total history 24 (8 new c17-c24); rejected 27 (all new c17-c25). Guard: c17-c24 each 1 halving + 1 enlargement (level 1), accepted at h1/enlarge1; c25 11 halvings h0-h10 stop. 8 enlargements total; 19 halving-policy rejections. Job ran pre-combined-rejection guard patch.
- Healing 0/0 all rows; no snap exception/documented snap accept.
- Elements accepted max/final **13,450** (4,990 Q4 + 8,460 T3, 9,358 nodes).
- Cost: continuation cycles17-25 **{metrics['cost']['continuation_new_cycles17_25']['total_cycle_sec']} s** incl rejected **{metrics['cost']['continuation_new_cycles17_25']['rejected_total_cycle_sec']} s** (solver rejected {metrics['cost']['continuation_new_cycles17_25']['rejected_solver_sec']} s); earlier diagnostic history pre-c17 **{metrics['cost']['earlier_diagnostic_history_before_cycle17']['total_cycle_sec']} s**; recorded history total **{metrics['cost']['recorded_history_totals']['total_cycle_sec']} s**.
- RF-u CSV: `{csvp.name}`; overlay: `{overlay.name}`; mesh: `{imgpaths['mesh_only'].name}`; damage: `{imgpaths['damage_only'].name}`. Thesis Case 1 result not replaced.
"""
(OUT/"C1_FINAL_HARVEST_20261226.md").write_text(md,encoding="utf-8")
print(json.dumps({"peak":metrics["peak"],"final":terminal,"status":metrics["status"],"guard":metrics["guard_counts"],"elements":metrics["elements"],"cost_cont":metrics["cost"]["continuation_new_cycles17_25"],"cost_old":metrics["cost"]["earlier_diagnostic_history_before_cycle17"],"theory_tip":metrics["crack_path"]["final_tip_max_x_d_ge_0p5"]},indent=2))
