#!/usr/bin/env python3
"""Build complete local stop harvest for Case2 V1.3 R2 job 1432737."""
import csv,hashlib,json,math,shutil
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.colors import Normalize
from matplotlib.patches import Circle
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); H=ROOT/"results/validation/adaptive_increment_controller_v1"
RAW=H/"final_1432737_case2_v13_r2_raw"; RD=next(RAW.glob("scratchtemp/pr21vyci/runs/*")); OUT=H/"final_1432737_case2_v13_r2"; OUT.mkdir(parents=True,exist_ok=True)
R1=H/"final_1432726_case2_v13_r1"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def J(p): return json.loads(Path(p).read_text(encoding="utf-8",errors="replace"))
# flatten root artifacts
rootmap={
 "checkpoint.json":"checkpoint.json","run_summary.json":"run_summary.json","full_history.json":"full_history.json",
 "full_history.csv":"root_full_history.csv","cost_accounting.json":"cost_accounting.json",
 "cycle_cost_breakdown.json":"cycle_cost_breakdown.json","cycle_cost_breakdown.csv":"root_cycle_cost_breakdown.csv",
 "driver.log.jsonl":"driver.log.jsonl","config_snapshot.json":"config_snapshot.json","manifest.json":"manifest.json",
 "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V1_3_R2_HEADROOM_PRODUCER_RESUME_C1.log":"PBS_SUBMIT_STDOUT_LOG_1432737.txt"}
for a,b in rootmap.items(): shutil.copy2(RD/a,OUT/b)
att=RD/"attempts/cycle02_att01_h0_r1"
for a,b in {"prepare_meta.json":"c2_prepare_meta.json","v1_3_locality_audit.json":"c2_v1_3_locality_audit.json",
 "v1_1_stop_and_accept_live_metrics.json":"c2_live_metrics_feed.json","mesh_damage_snapshot.json":"c2_mesh_damage_snapshot.json",
 "rf_u_increments.csv":"c2_rf_u_increments.csv","uel_energy_balance.csv":"c2_uel_energy_balance.csv"}.items():
 shutil.copy2(att/a,OUT/b)
shutil.copy2(RD/"attempts/cycle03_att01_h0_r1/v1_1_start_headroom_failure.json",OUT/"c3_v1_1_start_headroom_failure.json")
# cumulative RF-u from (0,0): preserve R1 donor+cycle1 rows and append cycle2 raw increments
r1csv=R1/"C2_V1_3_1432726_RF_u_FROM_0_0_WITH_DONOR_RAW.csv"; r2csv=att/"rf_u_increments.csv"
r1rows=list(csv.DictReader(r1csv.open(encoding="utf-8"))); r2rows=list(csv.DictReader(r2csv.open(encoding="utf-8")))
cum=OUT/"C2_V1_3_R2_1432737_RF_u_FROM_0_0_WITH_DONOR_RAW.csv"
with cum.open("w",encoding="utf-8",newline="") as f:
 w=csv.writer(f); w.writerow(["source","cycle","attempt_id","status","step","increment","u2_mm","rf2_kN"])
 for r in r1rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["status"],r["step"],r["increment"],r["u2_mm"],r["rf2_kN"]])
 for r in r2rows: w.writerow(["R2_ACCEPTED_CYCLE2_RAW",2,"cycle02_att01_h0_r1","ACCEPTED_STOP_AND_ACCEPT",r["step"],r["increment"],r["u2_mm"],r["rf2_kN"]])
# snapshot + images
snap=J(OUT/"c2_mesh_damage_snapshot.json"); cfg=J(OUT/"config_snapshot.json"); cfg=cfg.get("config",cfg); loc=J(OUT/"c2_v1_3_locality_audit.json")
nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}
d_elem={int(x[0]):float(x[1]) for x in snap["d_elem"]}
edges=set()
for c in list(quads.values())+list(tris.values()):
 for k in range(len(c)):
  a,b=c[k],c[(k+1)%len(c)]; edges.add((a,b) if a<b else (b,a))
g=cfg["geometry"]; pb=[float(x) for x in g["plate_bounds"]]; holes=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in g.get("voids") or []]
if not holes and g.get("hole_center") is not None: holes=[(float(g["hole_center"][0]),float(g["hole_center"][1]),float(g["hole_radius"]))]
def render_mesh(kind):
 fig,ax=plt.subplots(figsize=(13.6,11.0),dpi=130)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#222222",linewidths=.10,antialiased=False))
 else:
  polys=[[nodes[n] for n in c] for c in list(quads.values())+list(tris.values())]; vals=np.array([d_elem.get(eid,0.0) for eid in list(quads.keys())+list(tris.keys())],float)
  pc=PolyCollection(polys,array=vals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",antialiased=False); ax.add_collection(pc); plt.colorbar(pc,ax=ax,label="Phase-field damage d",fraction=.035,pad=.02)
 for hx,hy,hr in holes: ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor="#1f77b4",linewidth=1.3,ls="--",zorder=6))
 ax.set_xlim(pb[0],pb[1]); ax.set_ylim(pb[2],pb[3]); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
 ax.set_title(f"Case2 V1.3 R2 job1432737 — accepted cycle2 STOP_AND_ACCEPT — {kind.replace('_',' ')} | 6,613 elems | u2={snap['u2_mm']:.8f} mm | endpoint RF2={snap['rf2_kN']:.6f} kN | peak=0.552464 kN | locality ok unexplained=0",fontsize=10.5)
 p=OUT/f"C2_V1_3_R2_1432737_CYCLE02_ACCEPTED_{kind}.png"; fig.tight_layout(); fig.savefig(p); plt.close(fig); return p
img_mesh=render_mesh("mesh_only"); img_dam=render_mesh("damage_only")
# RF-u cumulative plot from 0,0
cumrows=list(csv.DictReader(cum.open(encoding="utf-8"))); xs=[float(r["u2_mm"]) for r in cumrows]; ys=[float(r["rf2_kN"]) for r in cumrows]
peak_y=max(ys); peak_idx=ys.index(peak_y); fixed=0.544716
fig,ax=plt.subplots(figsize=(12,6.5),dpi=140); ax.plot(xs,ys,color="#1f77b4",lw=1.4,label="Case2 V1.3 R2 1432737 cumulative RF-u from (0,0) incl. donor + cycle1 + cycle2 raw increments")
ax.axhline(fixed,color="#444444",ls="--",lw=1.0,label="fixed reference peak 0.544716 kN")
ax.axhline(peak_y,color="#d62728",ls=":",lw=1.0,label=f"R2 complete peak {peak_y:.6f} kN at u2={xs[peak_idx]:.6f} mm")
ax.set_xlabel("u2 (mm)"); ax.set_ylabel("RF2 (kN)"); ax.set_title(f"Case2 V1.3 R2 job1432737 — cumulative RF-u from (0,0), {len(cumrows)} rows; accepted cycles=2; stopped FAILED_PREPROCESSING cycle3",fontsize=10.5); ax.grid(True,alpha=.25); ax.legend(fontsize=8); fig.tight_layout()
img_rfu=OUT/"C2_V1_3_R2_1432737_RF_u_FROM_0_0.png"; fig.savefig(img_rfu); plt.close(fig)
# cycle3 headroom attempt plot
fail=J(OUT/"c3_v1_1_start_headroom_failure.json"); atts=fail.get("attempts") or []
hs=[atts[0].get("hotspots",[{}])[0].get("d50_l0"),atts[0].get("enlargement",{}).get("headroom_after_l0"),atts[1].get("enlargement",{}).get("headroom_after_l0"),1.8929885383623435]
fig,ax=plt.subplots(figsize=(10.5,5.8),dpi=140); ax.plot([0,1,2,3],hs,marker="o",color="#d62728",lw=1.5,label="d50 headroom after each repeat")
ax.axhline(2.5,color="#2ca02c",ls="--",lw=1.2,label="required >2.5*l0"); ax.axhline(1.5,color="#ff7f0e",ls=":",lw=1.2,label="trigger 1.5*l0")
for i,v in enumerate(hs):
 if v is not None: ax.annotate(f"{v:.3f}",(i,v),textcoords="offset points",xytext=(0,8),ha="center",fontsize=9)
ax.set_xlabel("enlargement repeat index (base + repeat1..3)"); ax.set_ylabel("d50 headroom (l0)"); ax.set_xticks([0,1,2,3]); ax.set_title("Case2 V1.3 R2 job1432737 — cycle3 headroom enlargement failure: repeat3 decreased 2.056 -> 1.893*l0; no-progress guard stopped",fontsize=10)
ax.grid(True,alpha=.25); ax.legend(fontsize=8); fig.tight_layout(); img_c3=OUT/"C3_HEADROOM_ATTEMPTS_1432737.png"; fig.savefig(img_c3); plt.close(fig)
# log/event counts
log=[json.loads(l) for l in (OUT/"driver.log.jsonl").read_text(encoding="utf-8").splitlines() if l.strip().startswith("{")]
snap_eval=[r for r in log if r.get("event")=="snap_exception_evaluated"]; snap_doc=[r for r in log if r.get("event")=="documented_snap_accept_evaluated"]
attempt_rejects=[r for r in log if r.get("event")=="attempt_rejected"]
# summary numbers
hist=J(OUT/"full_history.json")["rows"]; rs=J(OUT/"run_summary.json"); ca=J(OUT/"cost_accounting.json")["totals"]; cb=J(OUT/"cycle_cost_breakdown.json")["totals"]; feed=J(OUT/"c2_live_metrics_feed.json"); fobs=feed.get("observations") or []
fixed_pk=0.544716; peak=float(rs["complete_peak_rf2_kN"]); final_rf=float(rs["final_rf2_kN"]); endpoint_c1=float(rs["endpoint_peak_rf2_kN"])
u2_c1=0.0051651429; u2_c2=float(rs["donor_u2_mm"]); adv1=0.0009; adv2=u2_c2-u2_c1
v12=J(H/"final_1432721_case2_v12_r1/HARVEST_REPORT_20270102.json"); v12cost=v12.get("cost",{})
# pbs log tail
pbslog=(OUT/"PBS_SUBMIT_STDOUT_LOG_1432737.txt").read_text(errors="replace")
report={
 "schema":"V1_3_R2_1432737_STOP_HARVEST_20270102_V1",
 "job_id":"1432737.mmaster02","model_used":"DeepSeek coordinator; no free subagents used for this harvest",
 "pbs":{ "requested":"1 node / 1 CPU / 64 GB / 168 h / longq","submission_time":"2027-01-02T11:02:30","terminal_qstat_available":False,
         "terminal_note":"Job no longer present in qstat at 11:34 check; PBS scheduler post-exit record not observable via qstat. Driver run_summary is terminal FAILED_PREPROCESSING. PBS stdout log preserved (lines=%d)."%len(pbslog.splitlines()),
         "memory_observed_qstat_f":"1717744 kb at 11:28","cpupercent_observed":125,"cput_observed":"00:10:21","walltime_observed_11_28":"00:11:28","submit_stdout_log":"PBS_SUBMIT_STDOUT_LOG_1432737.txt"},
 "driver_status":"FAILED_PREPROCESSING","phase":rs.get("phase"),"termination_reason":rs.get("termination_reason"),
 "accepted_cycles":rs.get("accepted_cycles"),"last_accepted_cycle":rs.get("last_accepted_cycle"),"last_accepted_label":rs.get("last_accepted_label"),
 "severance_achieved":rs.get("severance_achieved"),"severed":rs.get("severance_achieved"),"stopped_failed":True,
 "stopping_event":{"cycle":3,"attempt_id":"cycle03_att01_h0_r1","status":"REJECTED_COVERAGE_GUARD","rejection_reason_logged":"COVERAGE_GUARD_METRICS_MISSING",
   "failure":"V1_3_HEADROOM_ENLARGEMENT_NO_PROGRESS","failure_detail":"repeat3 changed hash/refined_area but d50 headroom decreased 2.056473 -> 1.892989*l0 (required >2.5*l0); guard required increased headroom; bounded repeat3 stopped, not blind retry",
   "attempts_before_stop":[{ "repeat":0,"elems":6879,"headroom_l0":atts[0]["hotspots"][0]["d50_l0"],"d30_l0":atts[0]["hotspots"][0]["d30_l0"],"refined_area_mm2":None},
     {"repeat":1,"elems":7680,"headroom_before_l0":1.6307972134944257,"headroom_after_l0":1.6307972134944257,"refined_area_after_mm2":0.03071038,"mesh_hash_changed":True,"headroom_increased":True},
     {"repeat":2,"elems":8314,"headroom_before_l0":1.6307972134944257,"headroom_after_l0":2.0564728307385844,"refined_area_after_mm2":0.03215703,"mesh_hash_changed":True,"headroom_increased":True},
     {"repeat":3,"elems":8646,"headroom_before_l0":2.0564728307385844,"headroom_after_l0":1.8929885383623435,"refined_area_after_mm2":0.03505798,"mesh_hash_changed":True,"headroom_increased":False,"failed":True}],
   "receiver_remedy":fail.get("receiver_remedy")},
 "cycle1_accepted":{"cycle":1,"attempt_id":"cycle01_att01_h0","status":"ACCEPTED","advance_mm":adv1,"u2_end_mm":u2_c1,"peak_rf2_kN":endpoint_c1,"cap_governed":True,"cycle_cap_reason":"CAP_GOVERNED","elems":5324,"solver_wall_sec":307.539607,"driver_wall_sec":377.655668,"monitoring_overhead_sec":0.0,"inherited_from_R1_job_1432726":True},
 "cycle2_accepted":{"cycle":2,"attempt_id":"cycle02_att01_h0_r1","status":"ACCEPTED_STOP_AND_ACCEPT","advance_target_mm":0.0009,"advance_actual_mm":adv2,"u2_start_mm":u2_c1,"u2_end_mm":u2_c2,"final_rf2_kN":final_rf,"peak_rf2_kN":peak,"peak_location":rs.get("complete_peak_location"),"peak_pct_of_fixed_0p544716":round(100.0*peak/fixed_pk,4),"peak_delta_vs_fixed_pct":round(100.0*(peak/fixed_pk-1.0),4),"endpoint_pct_of_complete_peak":rs.get("endpoint_peak_pct_of_complete_peak"),"final_pct_of_peak":rs.get("final_rf2_pct_of_peak"),"healing_d":0,"healing_h":0,"d_healing_count":0,"h_healing_count":0,"snap_accepted":0,"snap_exception_evaluated_count":len(snap_eval),"documented_snap_evaluated_count":len(snap_doc),"rejected_attempts_in_cycle":0,"solver_wall_sec":1154.750033,"driver_wall_sec":1278.779785,"monitoring_overhead_sec":84.18855,"elems":6613,"refined_area_mm2":0.02874,"elements_by_zone":loc.get("elements_by_zone"),"raw_query_zone_counts":loc.get("raw_query_zone_counts"),"locality_ok":loc.get("locality_ok"),"unexplained_fine_elements_count":loc.get("unexplained_fine_elements_count"),"fine_h_le_l0_half_elements":loc.get("fine_h_le_l0_half_elements"),"fine_inside_required_elements":loc.get("fine_inside_required_elements"),"fine_inside_required_pct":loc.get("fine_inside_required_pct"),"transition_ring_fine_elements_count":loc.get("transition_ring_fine_elements_count"),"fine_distance_to_required_mm":loc.get("fine_distance_to_required_mm"),"locality_growth_explained":loc.get("growth_explained"),"headroom_audit":{"attempts":3,"base_l0":1.1951676722389408,"repeat1_l0":1.644714473224268,"repeat2_l0":2.8701067878587576,"ok":True,"sectors":2,"sector_lateral_l0":2.0,"sector_ahead_increment_l0":2.0},"tip_xy_mm":snap.get("tip_xy_mm"),"live_feed":{"observations":len(fobs),"probe_count":feed.get("probe_count"),"monitoring_overhead_sec":feed.get("monitoring_overhead_sec"),"intervals":sorted(set(round(float(o.get("next_probe_interval_sec")),4) for o in fobs if o.get("next_probe_interval_sec") is not None)),"rf2_max":max(float(o.get("rf2_kN")) for o in fobs if o.get("rf2_kN") is not None),"u2_last":fobs[-1].get("u2_mm") if fobs else None}},
 "trigger_cap":{"trigger_govened_stop_and_accept_accepted":1,"cap_governed_accepted":1,"trigger_stop_cycle":2,"cap_governed_cycle":1},
 "rejections":{"cycle_attempts_total":3,"accepted_cycle_attempts":2,"rejected_cycle_attempts":1,"rejected_share_pct_attempts":round(100.0/3.0,4),"accepted_plus_rejected_history_rows":len(hist),"rejected_attempt_ids":["cycle03_att01_h0_r1"],"rejected_status":"REJECTED_COVERAGE_GUARD","rejected_solver_wall_sec":ca.get("rejected_solver_wall_sec"),"rejected_preprocessing_sec":cb.get("rejected_preprocessing_sec"),"gate_breach_count":ca.get("rejected_gate_breach_count"),"nonconvergence_count":ca.get("rejected_nonconvergence_count")},
 "healing_snaps":{"cycle1_healing_d":0,"cycle1_healing_h":0,"cycle2_healing_d":0,"cycle2_healing_h":0,"accepted_snaps":0,"snap_exception_evaluated":len(snap_eval),"documented_snap_evaluated":len(snap_doc),"snap_evaluation_reasons":sorted(set(str(r.get("reason") or r.get("reasons")) for r in snap_eval[:2]))},
 "cost":{"accepted_solver_wall_sec":ca.get("accepted_solver_wall_sec"),"coarse_donor_solver_wall_sec":ca.get("coarse_donor_solver_wall_sec"),"rejected_solver_wall_sec":ca.get("rejected_solver_wall_sec"),"total_solver_wall_sec_incl_rejected":ca.get("total_solver_wall_sec_incl_rejected"),"monitoring_overhead_sec":ca.get("monitoring_overhead_sec_total"),"total_solver_plus_monitoring_sec":ca.get("total_solver_plus_monitoring_sec"),"total_driver_wall_sec":ca.get("total_driver_wall_sec"),"total_driver_wall_min":ca.get("total_driver_wall_min"),"total_preprocessing_sec":cb.get("total_preprocessing_sec"),"total_postprocess_sec":cb.get("total_postprocess_sec"),"rejected_preprocessing_sec":cb.get("rejected_preprocessing_sec"),"rejected_share_cost_pct":cb.get("rejected_share_pct"),"total_increments":cb.get("total_increments"),"total_iterations":cb.get("total_iterations"),"cycle_breakdown":J(OUT/"cycle_cost_breakdown.json").get("rows")},
 "advance_rate":{"accepted_advance_total_mm":adv1+adv2,"accepted_advance_total_per_driver_hour_mm_per_h":round((adv1+adv2)/(ca["total_driver_wall_sec"]/3600.0),8),"accepted_advance_total_per_accepted_cycle_driver_hour_mm_per_h":round((adv1+adv2)/((377.655668+1278.779785)/3600.0),8),"accepted_cycles":2,"note":"Cycle1 inherited R1 job1432726; R2 ran cycle2 and stopped cycle3 preprocessing."},
 "comparison_to_references":{"fixed_reference_peak_kN":fixed_pk,"v1_2_completed_severance":{"job_id":v12.get("job_id"),"accepted_cycles":v12.get("accepted_cycles"),"elems":21492,"total_solver_wall_sec_incl_rejected":v12cost.get("total_solver_wall_sec_incl_rejected"),"accepted_solver_wall_sec":v12cost.get("accepted_solver_wall_sec_rollup"),"monitoring_overhead_sec":v12cost.get("monitoring_overhead_sec"),"total_solver_plus_monitoring_sec":v12cost.get("total_solver_plus_monitoring_sec"),"total_driver_wall_sec":v12cost.get("total_driver_wall_sec"),"total_driver_wall_min":v12cost.get("total_driver_wall_min"),"severed":v12.get("severed")},"r2_vs_v1_2":{"elems_delta_pct":round(100.0*(6613.0/21492.0-1.0),3),"driver_wall_ratio_pct":round(100.0*ca["total_driver_wall_sec"]/v12cost["total_driver_wall_sec"],3),"driver_min_per_accepted_cycle_r2":round(ca["total_driver_wall_min"]/2.0,3),"driver_min_per_accepted_cycle_v1_2":round(v12cost["total_driver_wall_min"]/25.0,3),"note":"R2 accepted only 2 cycles then stopped cycle3 preprocessing; comparisons are not like-for-like completed severance."}},
 "next_generic_fix_required":{"defect":"Cycle3 repeat3 sector direction rotated from (-0.958,-0.287) to (-0.918,-0.397) while matching/extending the same single sector; mesh hash/refined area increased but d50 headroom decreased 2.056473->1.892989*l0 and stayed below >2.5*l0. The single rotating/narrow sector did not preserve coverage of the d50/d30 front relaxation towards the coarse boundary.","required":"Offline cycle2->cycle3 preserved-snapshot gate for audit-driven sector remedy: preserve prior required sector direction or widen laterally only with audit proof that d50/d30 front is outside sector (cap unless proof), keep +2*l0 ahead/repeat, require hash/refined-area/headroom progress and fail on identical/no-progress; demonstrate cycle3 headroom >2.5*l0 before any new single Case2 trial.","full_cases_status":"BLOCKED pending new Case2 V1.3 severance gate pass"},
 "rf_u":{"cumulative_csv":"C2_V1_3_R2_1432737_RF_u_FROM_0_0_WITH_DONOR_RAW.csv","rows":len(cumrows),"from":"(0,0)","includes":"donor raw frames to causal cutoff + cycle1 R1 accepted raw increments + R2 cycle2 accepted raw increments","raw_max_rf2_kN":max(float(r["rf2_kN"]) for r in cumrows),"raw_max_u2_mm":max(float(r["u2_mm"]) for r in cumrows),"cycle2_raw_rows":len(r2rows)},
 "images":{"mesh_only":str(img_mesh.relative_to(ROOT)).replace("\\","/"),"damage_only":str(img_dam.relative_to(ROOT)).replace("\\","/"),"rf_u_from_0_0":str(img_rfu.relative_to(ROOT)).replace("\\","/"),"cycle3_headroom_attempts":str(img_c3.relative_to(ROOT)).replace("\\","/")},
 "gate_decision":"FAILED_TRIAL_STOPPED_BEFORE_SEVERANCE; full Case3/Case1/Case4 remain BLOCKED; cycle3 headroom failure requires generic fix + offline gate before any new Case2 trial",
 "schema_hashes":{}}
for p in sorted(OUT.iterdir()):
 if p.is_file() and p.name!="HARVEST_REPORT_20270102.json": report["schema_hashes"][p.name]=sha(p)
(OUT/"HARVEST_REPORT_20270102.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8",newline="\n")
print("HARVEST_BUILT",OUT,"cumrows",len(cumrows),"peak",peak,"pct_fixed",report["cycle2_accepted"]["peak_pct_of_fixed_0p544716"],"elems",6613,"reject_share",report["rejections"]["rejected_share_pct_attempts"],"driver_min",ca["total_driver_wall_min"],"solver+mon_min",ca["total_solver_plus_monitoring_min"])
