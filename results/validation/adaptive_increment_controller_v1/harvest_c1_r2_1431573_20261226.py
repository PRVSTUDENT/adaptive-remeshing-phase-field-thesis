#!/usr/bin/env python3
"""Harvest Case1 R2 1431573 final state."""
from __future__ import annotations
import csv,hashlib,json,shutil
from pathlib import Path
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
OUT=HERE/"c1_r2_1431573_harvest_20261226"
EV=OUT/"evidence"
PRIOR=HERE/"c1_guardfix_final_harvest_20261226"
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
summary=json.loads((EV/"run_summary.json").read_text())
cp=json.loads((EV/"checkpoint.json").read_text())
hist=json.loads((EV/"full_history.json").read_text())["rows"]
acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]
rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
r2rej=[r for r in rej if int(r["cycle"])==25]
final=acc[-1]
assert int(final["cycle"])==24 and abs(float(final["u2_end_mm"])-0.007125)<1e-12 and abs(float(final["rf2_end_kN"])-0.44558794)<1e-8
# copy complete RF-u CSV from prior accepted curve (no new accepted cycles in R2)
csvp=OUT/"C1_V21DISC4L0_R2_FINAL_RF_u_FROM_ZERO_20261226.csv"
shutil.copyfile(PRIOR/"C1_V21DISC4L0_FINAL_RF_u_FROM_ZERO_20261226.csv",csvp)
rfu_rows=list(csv.DictReader(csvp.open(encoding="utf-8")))
# fixed and original curves from prior harvest evidence
fixed_pts=[(float(r["u2_mm"]),float(r["rf2_kn"])) for r in csv.DictReader((PRIOR/"evidence/normal_case1_1430160_rf_u.csv").open(encoding="utf-8"))]
fixed_peak=max(fixed_pts,key=lambda p:p[1])
orig_hist=json.loads((HERE/"autonomous_driver_v1_evidence/case1_real_v21disc4l0/full_history.json").read_text())["rows"]
orig_acc=sorted([r for r in orig_hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"]))
donor_rows=list(csv.DictReader((HERE/"C1_COARSE_DONOR_RF_u_FROM_ZERO_20261225.csv").open(encoding="utf-8")))
orig_pts=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in donor_rows]+[(float(r["u2_end_mm"]),float(r["rf2_end_kN"])) for r in orig_acc]
orig_peak=max(orig_pts,key=lambda p:p[1])
curve=[(float(r["u2_mm"]),float(r["rf2_kN"])) for r in rfu_rows]
peak=max(curve,key=lambda p:p[1]); terminal=curve[-1]
# snapshot from prior accepted c24 (same accepted state retained)
snap=json.loads((PRIOR/"evidence/attempts/cycle24_att03_h1_r5/mesh_damage_snapshot.json").read_text())
nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}
polys=[];dvals=[];edges=set()
for q in snap["quads"]:
 ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
 for k in range(4):
  a,b=ids[k],ids[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
for t in snap["tris"]:
 ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
 for k in range(3):
  a,b=ids[k],ids[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
assert len(polys)==13450; dvals=np.asarray(dvals,float)
imgpaths={}
for kind in ("mesh_only","damage_only"):
 fig=Figure(figsize=(19.2,10.8),dpi=100,facecolor="white"); canvas=FigureCanvasAgg(fig)
 fig.text(0.5,0.955,"Case 1 R2 1431573 — final accepted state (cycle 24; stopped cycle 25)",ha="center",va="center",fontsize=24,fontweight="bold")
 fig.text(0.5,0.912,"STOPPED_PHYSICAL_SNAP_EVENT · hold jump -5.0098% · u2 0.007125 mm · RF2 0.44558794 kN · 57.498% of retained peak 0.77496236 kN",ha="center",va="center",fontsize=12.5,color="#333333")
 fig.text(0.5,0.878,"13,450 elements (4,990 Q4 + 8,460 T3, 9,358 nodes) · healing 0/0 · no snap exception accepted · not severed · final tip x=0.782313 mm",ha="center",va="center",fontsize=12.5,color="#333333")
 ax=fig.add_axes([0.36,0.13,0.30,0.65]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box")
 ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.set_xticks([0,0.5,1]); ax.set_yticks([0,0.5,1]); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.12,antialiased=False)); ax.set_title("Final adaptive mesh — mesh only",fontsize=17,pad=10); outp=OUT/"C1_R2_FINAL_cycle24_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Final phase-field damage — damage only",fontsize=17,pad=10)
  cax=fig.add_axes([0.69,0.13,0.015,0.65]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d",fontsize=12); outp=OUT/"C1_R2_FINAL_cycle24_damage_only.png"
 canvas.draw(); Imagearr=np.asarray(canvas.buffer_rgba())[:,:,:3]; assert Imagearr.shape==(1080,1920,3); Image.fromarray(Imagearr).save(outp); imgpaths[kind]=outp
# overlay
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def plot_ax(ax,zoom):
 ax.plot([p[0] for p in fixed_pts],[p[1] for p in fixed_pts],color="#111111",lw=1.7,label="Fixed mesh 1430160 (peak 0.793233 kN, severed 0.247% peak)")
 ax.plot([p[0] for p in orig_pts],[p[1] for p in orig_pts],color="#1f77b4",lw=1.5,label="Previous thesis incremental 1431138 (peak 0.753083 kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"Case1 R2 1431573 retained c1-c24 (peak {peak[1]:.6f} kN; stop 0.4456 kN)")
 if zoom: ax.set_xlim(0,0.0075); ax.set_ylim(0,0.86)
 else: ax.set_xlim(0,0.010); ax.set_ylim(0,0.86)
 ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.tick_params(labelsize=9)
ax1=fig.add_axes([0.07,0.55,0.90,0.36]); plot_ax(ax1,False); ax1.set_title("Full displacement range",fontsize=11); ax1.legend(loc="upper right",fontsize=7.5,framealpha=0.95)
ax2=fig.add_axes([0.07,0.10,0.90,0.36]); plot_ax(ax2,True); ax2.set_title("Peak/post-peak zoom (u2 <= 0.0075 mm)",fontsize=11); ax2.legend(loc="upper left",fontsize=7.5,framealpha=0.95)
fig.text(0.5,0.965,"Case 1 R2 1431573 RF-u overlay from (0,0): fixed mesh, previous thesis incremental and retained accepted curve",ha="center",va="center",fontsize=14,fontweight="bold")
overlay=OUT/"C1_R2_FINAL_RF_u_OVERLAY_20261226.png"; canvas.draw(); arr=np.asarray(canvas.buffer_rgba())[:,:,:3]; Image.fromarray(arr).save(overlay)
# cost
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
new=[r for r in cc if r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)>=25]
old=[r for r in cc if r not in new]
def sums(rs,k): return round(sum(float(r.get(k) or 0) for r in rs),3)
metrics={
 "schema":"C1_R2_1431573_HARVEST_V1","date":"2026-12-26","case_id":"case1",
 "pbs":{"job_id":"1431573.mmaster02","job_name":"PK_AUTODRV_C1_SINGLEJOB_EQ_V21DISC4L0_GUARDFIX_R2","queue":"longq","state":"F","exit_status":0,"walltime":"00:51:15","walltime_sec":3075,"cput":"00:50:24","cput_sec":3024,"exec_host":"mnode005/1","qtime_local":"2026-12-26 15:40:58","stime_local":"2026-12-26 16:04:47"},
 "termination_reason":summary["termination_reason"],"status":summary["status"],"phase":summary["phase"],
 "last_accepted_cycle":24,"last_accepted_attempt":final["attempt_id"],"complete_fracture_reached":False,"severed":False,
 "retained_peak_rf2_kN":0.77496236,"final_u2_mm":terminal[0],"final_rf2_kN":terminal[1],"terminal_rf2_pct_of_peak":summary["final_rf2_pct_of_peak"],
 "severance_threshold_kN":summary["severance_threshold_kN"],"target_check":"RF2<=0.038748118 kN NOT reached (final 0.44558794 kN)",
 "peak":{"solver_increment_kN":peak[1],"solver_u2_mm":peak[0],"fixed_peak_kN":fixed_peak[1],"fixed_delta_kN":peak[1]-fixed_peak[1],"fixed_delta_pct":100*(peak[1]-fixed_peak[1])/fixed_peak[1],"previous_thesis_peak_kN":orig_peak[1]},
 "r2_stop_cycle":{"cycle":25,"attempts":len(r2rej),"accepted":0,"enlarge_events":2,"enlarge_levels_used":[1,2],"coverage_halving_events":0,"gate_breach_halvings":3,"final_halving_level":3,"final_enlarge_level":2,
                  "attempts_detail":[{"attempt_id":r["attempt_id"],"status":r["status"],"halving_level":r["halving_level"],"coverage_enlarge_level":r.get("coverage_enlarge_level"),"policy":r.get("coverage_rollback_policy"),"rf2_kN":r.get("rf2_end_kN"),"pct_peak":r.get("rf2_pct_of_peak"),"elems":r.get("elems"),"reasons":r.get("rejection_reasons")} for r in r2rej]},
 "history_rejections_total":len(rej),"accepted_cycles_total":len(acc),
 "guard":{"r2_cycle25_enlargements":2,"r2_cycle25_coverage_halvings":0,"r2_cycle25_gate_breach_halvings":3,"history_previous_rejections":len(rej)-len(r2rej),"total_rejected":len(rej)},
 "healing":{"accepted_d_max":max(int(r.get("d_healing_count") or 0) for r in acc),"accepted_h_max":max(int(r.get("h_healing_count") or 0) for r in acc),"all_rows_d_max":max(int(r.get("d_healing_count") or 0) for r in hist),"all_rows_h_max":max(int(r.get("h_healing_count") or 0) for r in hist)},
 "snaps":{"snap_exception_applied_count":sum(1 for r in acc if r.get("snap_exception_applied")),"documented_snap_accept_count":sum(1 for r in acc if r.get("documented_snap_accept")),
          "r2_rejected_snap_reasons":"att03-att06 evaluated RF2_NOT_BELOW_THRESHOLD; no snap exception accepted; stop STOPPED_PHYSICAL_SNAP_EVENT after 4 gate-breach attempts max_halvings3"},
 "elements":{"final_accepted":13450,"final_q4":4990,"final_t3":8460,"final_nodes":9358,"r2_max_rejected":max(int(r.get("elems") or 0) for r in r2rej),"history_accepted_max":max(int(r["elems"]) for r in acc)},
 "cost":{"pbs_walltime_sec":3075,"pbs_cput_sec":3024,
         "r2_continuation_cycle25":{"attempts":len(new),"accepted":0,"rejected":6,"preprocessing_sec":sums(new,"preprocessing_sec"),"solver_sec":sums(new,"abaqus_solve_sec"),"postprocess_sec":sums(new,"postprocess_sec"),"total_cycle_sec":sums(new,"total_cycle_sec"),"rejected_total_cycle_sec":sums([r for r in new if r.get("accepted")!="true"],"total_cycle_sec"),"rejected_solver_sec":sums([r for r in new if r.get("accepted")!="true"],"abaqus_solve_sec")},
         "earlier_history_before_cycle25":{"rows":len(old),"accepted":sum(1 for r in old if r.get("accepted")=="true"),"rejected":sum(1 for r in old if r.get("accepted")!="true"),"preprocessing_sec":sums(old,"preprocessing_sec"),"solver_sec":sums(old,"abaqus_solve_sec"),"postprocess_sec":sums(old,"postprocess_sec"),"total_cycle_sec":sums(old,"total_cycle_sec"),"note":"includes coarse_donor + accepted c1-c24 + prior c17-c24 rejected history"},
         "recorded_history_totals":json.loads((EV/"cycle_cost_breakdown.json").read_text())["totals"]},
 "rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(rfu_rows),"peak":list(peak),"terminal":list(terminal),"note":"identical accepted c1-c24 curve retained; R2 added zero accepted cycles (cycle25 all 6 attempts rejected)"},
 "images":{"mesh_only":str(imgpaths["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgpaths["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},
 "source_files":{"full_history_sha256":sha(EV/"full_history.json"),"run_summary_sha256":sha(EV/"run_summary.json"),"checkpoint_sha256":sha(EV/"checkpoint.json")},
 "thesis_case1_result_replaced":False
}
(OUT/"C1_R2_HARVEST_20261226.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
md=f"""# Case 1 R2 1431573 final harvest

- PBS **1431573.mmaster02**: F, Exit0, longq, walltime **00:51:15** (3075 s), cput 00:50:24.
- Termination: **{summary['status']}** — `{summary['termination_reason']}` at cycle 25 attempt6 h3/enlarge2 (`RF2_HOLD_JUMP_-5.0098PCT_OUTSIDE_PM5PCT`); no new accepted cycle.
- Last accepted **cycle 24** `cycle24_att03_h1_r5`: u2 **0.007125 mm**, RF2 **0.44558794 kN**, **57.498%** of retained peak **0.77496236 kN**; target RF2<=0.038748118 kN **NO**.
- Guard R2: cycle25 2 coverage enlargements (levels 1,2), 0 coverage halvings, then 4 gate-breach attempts with 3 advance halvings h0→h3; 6 rejected; history prior rejected 16, total 22.
- Healing 0/0; no snap exception accepted (all gate breaches RF2_NOT_BELOW_THRESHOLD).
- Elements: final accepted **13,450** (4,990 Q4 + 8,460 T3, 9,358 nodes); R2 max rejected 18,476; history accepted max 13,450.
- Cost: R2 continuation cycle25 **{metrics['cost']['r2_continuation_cycle25']['total_cycle_sec']} s** (6 rejected, solver {metrics['cost']['r2_continuation_cycle25']['solver_sec']} s); earlier history pre-c25 **{metrics['cost']['earlier_history_before_cycle25']['total_cycle_sec']} s**; recorded total **{metrics['cost']['recorded_history_totals']['total_cycle_sec']} s**.
- RF-u CSV: `{csvp.name}`; overlay `{overlay.name}`; images `{imgpaths['mesh_only'].name}`, `{imgpaths['damage_only'].name}`.
- Case2 R2 1431575 started automatically R longq at 16:56:16; Case3 R3 1431565 and fixed Case2 1431472 unchanged.
"""
(OUT/"C1_R2_HARVEST_20261226.md").write_text(md,encoding="utf-8")
print(json.dumps({"termination":summary["termination_reason"],"last_cycle":24,"final":terminal,"pct":summary["final_rf2_pct_of_peak"],"target":summary["severance_threshold_kN"],"r2_rej":len(r2rej),"cost":metrics["cost"]["r2_continuation_cycle25"],"oldcost":metrics["cost"]["earlier_history_before_cycle25"]},indent=2))
