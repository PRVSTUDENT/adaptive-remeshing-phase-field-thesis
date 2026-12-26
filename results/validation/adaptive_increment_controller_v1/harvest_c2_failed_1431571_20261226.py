#!/usr/bin/env python3
"""Harvest and diagnose failed Case2 R=6*l0 autodrive 1431571."""
from __future__ import annotations
import csv,gzip,hashlib,json,math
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
OUT=HERE/"c2_failed_1431571_harvest_20261226"
EV=OUT/"evidence"
def sha(p):
 h=hashlib.sha256()
 with Path(p).open("rb") as f:
  for c in iter(lambda:f.read(1<<20),b""): h.update(c)
 return h.hexdigest().upper()
summary=json.loads((EV/"run_summary.json").read_text()) if (EV/"run_summary.json").is_file() else None
cp=json.loads((EV/"checkpoint.json").read_text())
hist=json.loads((EV/"full_history.json").read_text())["rows"]
acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]
rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
# donor curve
donor_obj=json.load(gzip.open(EV/"donor_odb_extract.json.gz","rt",encoding="utf-8"))
donor_rows=[]
for fr in donor_obj["steps"][0]["frames"]:
 inc=int(fr["increment"])
 if inc>311: continue
 u=float(fr["rp_u"]["999999"][1]); rf=0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])
 donor_rows.append((inc,u,rf))
assert len(donor_rows)>300,len(donor_rows)
# accepted curve donor + c1 increments
curve=[(u,rf) for _,u,rf in donor_rows]; csv_rows=[{"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":u,"rf2_kN":rf} for inc,u,rf in donor_rows]
for r in acc:
 aid=r["attempt_id"]; p=EV/"attempts"/aid/"rf_u_increments.csv"; assert p.is_file(),p
 for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))):
  u=float(x["u2_mm"]); rf=float(x["rf2_kN"]); curve.append((u,rf))
  csv_rows.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":aid,"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":u,"rf2_kN":rf})
peak=max(curve,key=lambda p:p[1]); terminal=curve[-1]
assert abs(peak[1]-0.52069294)<1e-7 and abs(terminal[1]-0.52063799)<1e-7 and abs(terminal[0]-0.00486514)<1e-5
csvp=OUT/"C2_V21DISC6L0_FAILED1431571_RF_u_FROM_ZERO_20261226.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
 for x in csv_rows: w.writerow([x["source"],x["cycle"],x["attempt_id"],x["step"],x["increment"],f"{x['u2_mm']:.12g}",f"{x['rf2_kN']:.12g}"])
# fixed and previous thesis curves
fixed_pts=[(float(r["u2_mm"]),float(r["rf2_kn"])) for r in csv.DictReader((EV/"normal_case2_1430228_rf_u.csv").open(encoding="utf-8"))]
fixed_peak=max(fixed_pts,key=lambda p:p[1])
orig_hist=json.loads((HERE/"autonomous_driver_v1_evidence/case2_real_v21/full_history.json").read_text())["rows"]
orig_acc=sorted([r for r in orig_hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")],key=lambda r:int(r["cycle"]))
orig_pts=[(u,rf) for _,u,rf in donor_rows]+[(float(r["u2_end_mm"]),float(r["rf2_end_kN"])) for r in orig_acc]
orig_peak=max(orig_pts,key=lambda p:p[1])
# snapshot last accepted c1
snap=json.loads((EV/"attempts/cycle01_att01_h0/mesh_damage_snapshot.json").read_text())
nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}
dn={int(x[0]):float(x[1]) for x in snap["d_node"]}
polys=[];dvals=[];edges=set();allconn={}
for q in snap["quads"]:
 eid=int(q[0]); ids=[int(x) for x in q[1:]]; allconn[eid]=ids
 polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
 for k in range(4):
  a,b=ids[k],ids[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
for t in snap["tris"]:
 eid=int(t[0]); ids=[int(x) for x in t[1:]]; allconn[eid]=ids
 polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
 for k in range(3):
  a,b=ids[k],ids[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
assert len(polys)==6471,len(polys)
dvals=np.asarray(dvals,float)
imgpaths={}
for kind in ("mesh_only","damage_only"):
 fig=Figure(figsize=(19.2,10.8),dpi=100,facecolor="white"); canvas=FigureCanvasAgg(fig)
 fig.text(0.5,0.955,"Case 2 R=6*l0 autodrive 1431571 — last accepted state (cycle 1; failed cycle 2 prepare)",ha="center",va="center",fontsize=23,fontweight="bold")
 fig.text(0.5,0.912,"PBS F/Exit1 · u2 0.0048651429 mm · RF2 0.52063799 kN · 100% of peak · cycle2_att02_h0 prep DONOR_H_GUARD_UNSATISFIED",ha="center",va="center",fontsize=12.5,color="#333333")
 fig.text(0.5,0.878,"6,471 elements (4,993 Q4 + 1,478 T3) · hole untouched · healing 0/0 · no snap exception · donor_fix: strict band h targeting + post-repair reinforcement",ha="center",va="center",fontsize=12.5,color="#333333")
 ax=fig.add_axes([0.36,0.13,0.30,0.65]); ax.set_xlim(0,1); ax.set_ylim(0,1); ax.set_aspect("equal",adjustable="box")
 ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.set_xticks([0,0.5,1]); ax.set_yticks([0,0.5,1]); ax.tick_params(labelsize=10)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.12,antialiased=False))
  ax.set_title("Last accepted mesh — mesh only",fontsize=17,pad=10); outp=OUT/"C2_FAILED1431571_last_accepted_c1_mesh_only.png"
 else:
  pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False)
  ax.add_collection(pc); ax.set_title("Last accepted phase-field damage — damage only",fontsize=17,pad=10)
  cax=fig.add_axes([0.69,0.13,0.015,0.65]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage, d",fontsize=12)
  outp=OUT/"C2_FAILED1431571_last_accepted_c1_damage_only.png"
 canvas.draw(); arr=np.asarray(canvas.buffer_rgba())[:,:,:3]; assert arr.shape==(1080,1920,3); Image.fromarray(arr).save(outp); imgpaths[kind]=outp
# overlay
fig=Figure(figsize=(15.5,9.2),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
def plot_ax(ax,zoom):
 ax.plot([p[0] for p in fixed_pts],[p[1] for p in fixed_pts],color="#111111",lw=1.7,label=f"Fixed Case2 1430228 (peak {fixed_peak[1]:.6f} kN)")
 ax.plot([p[0] for p in orig_pts],[p[1] for p in orig_pts],color="#1f77b4",lw=1.5,label=f"Previous thesis incremental 1430823 (peak {orig_peak[1]:.6f} kN)")
 ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=2.0,label=f"Case2 R=6l0 adaptive 1431571 (accepted c1 peak {peak[1]:.6f} kN; failed c2 prepare)")
 if zoom: ax.set_xlim(0,0.0056); ax.set_ylim(0,0.68)
 else: ax.set_xlim(0,0.0085); ax.set_ylim(0,0.68)
 ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.tick_params(labelsize=9)
ax1=fig.add_axes([0.07,0.55,0.90,0.36]); plot_ax(ax1,False); ax1.set_title("Full displacement range",fontsize=11); ax1.legend(loc="upper right",fontsize=7.5,framealpha=0.95)
ax2=fig.add_axes([0.07,0.10,0.90,0.36]); plot_ax(ax2,True); ax2.set_title("Peak zoom (u2 <= 0.0056 mm)",fontsize=11); ax2.legend(loc="upper left",fontsize=7.5,framealpha=0.95)
fig.text(0.5,0.965,"Case 2 RF-u overlay from (0,0): fixed mesh, previous thesis incremental and failed 1431571 last accepted state",ha="center",va="center",fontsize=14,fontweight="bold")
overlay=OUT/"C2_FAILED1431571_RF_u_OVERLAY_20261226.png"; canvas.draw(); arr=np.asarray(canvas.buffer_rgba())[:,:,:3]; Image.fromarray(arr).save(overlay)
# metrics
cc=list(csv.DictReader((EV/"cycle_cost_breakdown.csv").open(encoding="utf-8")))
rej_cc=[r for r in cc if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")!="true"]
byc=defaultdict(lambda:{"rejections":0,"halve":0,"enlarge":0,"levels":[],"policies":[]})
for r in rej:
 c=int(r["cycle"]); e=byc[c]; e["rejections"]+=1; e["levels"].append(int(r["halving_level"])); e["policies"].append(r.get("coverage_rollback_policy"))
err_log=(EV/"submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX.log").read_text(encoding="utf-8",errors="replace")
err_line=next((ln for ln in err_log.splitlines() if "DONOR_H_GUARD_UNSATISFIED" in ln),"")
metrics={
 "schema":"C2_FAILED1431571_HARVEST_V1","date":"2026-12-26","case_id":"case2",
 "pbs":{"job_id":"1431571.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX","queue":"longq","state":"F","exit_status":1,
        "walltime":"00:38:46","walltime_sec":2326,"user_reported_elapsed_sec":2324,"cput":"00:36:44","exec_host":"mnode005/1","qtime_local":"2026-12-26 15:25:36","stime_local":"2026-12-26 15:25:43"},
 "failure":{"termination_reason":"PBS Exit1 during CYCLE2 attempt2 prepare (DONOR_H_GUARD_UNSATISFIED); no run_summary written; checkpoint phase=cycle_loop status=RUNNING in_progress=cycle02_att02_h0",
            "step":"prepare_cycle_attempt -> build_red_green_receiver (before Abaqus solve)","cycle":2,"attempt_id":"cycle02_att02_h0","attempt_index":2,"halving_level":0,"coverage_enlarge_level":1,
            "error_line":err_line,"exception":"RuntimeError: DONOR_H_GUARD_UNSATISFIED: receiver band h_max=0.006376626120759498 > allowed 0.00375 (iterations_used=2, required=1, cap=5)",
            "checkpoint_valid":True,"checkpoint_last_accepted_cycle":1},
 "last_accepted":{"cycle":1,"attempt_id":"cycle01_att01_h0","u2_mm":0.0048651429,"rf2_kN":0.52063799,"rf2_pct_of_peak":100.0,"status":"ACCEPTED"},
 "peak":{"solver_increment_kN":peak[1],"solver_u2_mm":peak[0],"gate_endpoint_peak_kN":0.52063799,"gate_peak_u2_mm":0.0048651429,"fixed_peak_kN":fixed_peak[1],"fixed_peak_u2_mm":fixed_peak[0],"previous_thesis_peak_kN":orig_peak[1],
         "delta_vs_fixed_kN":peak[1]-fixed_peak[1],"delta_vs_fixed_pct":100.0*(peak[1]-fixed_peak[1])/fixed_peak[1]},
 "complete_fracture_reached":False,"severed":False,"severance_threshold_note":"peak 0.52063799, canonical 5% threshold 0.0260319 kN not reached",
 "accepted_cycles_total":len(acc),"rejected_attempts_total":len(rej),"rejected_by_cycle":{str(k):v for k,v in byc.items()},
 "guard_counts":{"halving_rejections":sum(1 for r in rej if r.get("coverage_rollback_policy")!="enlarge_path_ahead_retry"),"enlarge_rejections":sum(1 for r in rej if r.get("coverage_rollback_policy")=="enlarge_path_ahead_retry"),"enlarge_events":1,"enlarge_levels_used":[1],
                 "note":"cycle1 accepted guard passed; cycle2 att1 combined damage4+coarse42+tip-boundary rejected -> enlarge_path_ahead_retry level1, advance unchanged 0.0006 mm; cycle2 att2 h0 enlarge1 failed in receiver prepare; zero halvings."},
 "healing":{"accepted_d_max":0,"accepted_h_max":0,"all_rows_d_max":0,"all_rows_h_max":0},
 "snaps":{"snap_exception_applied_count":0,"documented_snap_accept_count":0,"note":"snap ineligible BREACH_NOT_HOLD_JUMP_ONLY; accepted healing 0/0"},
 "elements":{"donor":6371,"accepted_final":6471,"accepted_q4":4993,"accepted_t3":1478,"accepted_nodes":6005,"rejected_c2_att1":6567,"failed_att2_prepare_mesh":None},
 "cost":{"pbs_walltime_sec":2326,"pbs_cput_sec":2204,"driver_cost_total_sec":2307.872,"coarse_donor_solve_sec":774.84,"accepted_c1_solve_sec":450.677,
         "rejected_solver_sec":874.744,"rejected_total_cycle_sec":961.809,"failed_prepare_overhead_sec":round(2326-2307.872,3),
         "note":"total includes coarse donor 806.501 s + accepted c1 539.561 s + rejected c2 att1 961.809 s; failed c2 att2 prepare not recorded in cycle table"},
 "error_messages":{"traceback_last":"DONOR_H_GUARD_UNSATISFIED: receiver band h_max=0.006376626120759498 > allowed 0.00375 (iterations_used=2, required=1, cap=5, worst=[three-node T3 near (0.5487,0.4684), (0.5527,0.4761), (0.5375,0.5450)])",
                   "root_cause":"Receiver h-target selection used relaxed gradual-ring h limits outside hotspot disc while donor_h_guard_eval enforces strict h<=l0/2 over the evaluated corridor/hotspot/final band; red-green green T3 elements were left/recreated above limit and arc-snapback/repair could further enlarge them after the loop had exited.",
                   "generic_fix":"Align receiver h-targeting and post-repair seeds with the exact strict donor_h_guard_eval band; after arc-snapback/repair re-refine guarded-band offenders within the existing iteration cap before raising. No gate weakening.",
                   "offline_reproduction":"Same worst elements reproduced; after fix receiver built 6745 elems with h_max=0.00344497 <= 0.00375, frac<=0.5l0=1.0, passed=True."},
 "corrected_submission":{"job_id":"1431575.mmaster02","job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V21DISC6L0_GUARDFIX_R2","state":"Q","queue":"longq","resume_from_cycle":1,"qtime_local":"2026-12-26 16:21:11","datacheck":"PASS_BOTH","submitted_exactly_one":True},
 "rfu":{"csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"rows":len(csv_rows),"peak":list(peak),"terminal":list(terminal),"mix":"donor 0-311 + accepted cycle1 solver increments"},
 "images":{"mesh_only":str(imgpaths["mesh_only"].relative_to(ROOT)).replace("\\","/"),"damage_only":str(imgpaths["damage_only"].relative_to(ROOT)).replace("\\","/"),"overlay":str(overlay.relative_to(ROOT)).replace("\\","/")},
 "source_files":{"config_snapshot_sha256":sha(EV/"config_snapshot.json"),"checkpoint_sha256":sha(EV/"checkpoint.json"),"driver_log_sha256":sha(EV/"driver.log.jsonl"),"snapshot_sha256":sha(EV/"attempts/cycle01_att01_h0/mesh_damage_snapshot.json")}
}
(OUT/"C2_FAILED1431571_HARVEST_20261226.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
md=f"""# Case 2 R=6*l0 autodrive 1431571 failure harvest and diagnosis

- PBS `1431571.mmaster02`: **F, Exit 1**, longq, walltime **00:38:46** (2326 s; reported 2324 s), cput 00:36:44.
- Failure: **cycle 2 attempt 2** `cycle02_att02_h0` at **prepare (`build_red_green_receiver`) before Abaqus solve**, enlarge level 1; `DONOR_H_GUARD_UNSATISFIED: receiver band h_max=0.0063766 > allowed 0.00375`.
- Peak retained so far: solver increment **{peak[1]:.8f} kN** at `u2={peak[0]:.10f} mm`; gate endpoint **0.52063799 kN** at `0.0048651429 mm`; complete fracture **NO**.
- Versus fixed 1430228 peak **0.54471624 kN**: delta **{peak[1]-fixed_peak[1]:+.8f} kN ({100*(peak[1]-fixed_peak[1])/fixed_peak[1]:+.4f}%)**; previous thesis incremental 1430823 peak {orig_peak[1]:.8f} kN.
- Guard: c1 passed; c2 att1 combined damage4+coarse42+tip boundary rejected → enlarge level1, advance unchanged `0.0006 mm`; c2 att2 failed prep; **1 enlargement, 0 halvings**.
- Healing 0/0; no snap exception.
- Elements: donor 6,371; accepted c1 **6,471** (4,993 Q4 + 1,478 T3, 6,005 nodes); rejected c2 att1 6,567.
- Cost: driver total **2307.872 s** = donor 806.501 + accepted c1 539.561 + rejected c2 att1 961.809; failed prepare overhead ~18.1 s vs PBS 2326 s.
- Root cause: strict evaluated-band h<=l0/2 guard vs relaxed gradual-ring h targets, plus post-snapback/repair movements after loop exit. Generic fix: exact strict evaluated-band targeting + post-repair guarded-band refinement within existing cap (offline repro: 6,745 elems, h_max 0.003445 <= 0.00375).
- Corrected R2 **1431575.mmaster02 Q longq** resuming valid c1 checkpoint.
- Artifacts: `{csvp.name}`, `{overlay.name}`, `{imgpaths['mesh_only'].name}`, `{imgpaths['damage_only'].name}`.
"""
(OUT/"C2_FAILED1431571_HARVEST_20261226.md").write_text(md,encoding="utf-8")
print(json.dumps({"failure":metrics["failure"],"last":metrics["last_accepted"],"peak":metrics["peak"],"guard":metrics["guard_counts"],"elements":metrics["elements"],"cost":metrics["cost"],"fixed_peak":fixed_peak,"orig_peak":orig_peak},indent=2))
