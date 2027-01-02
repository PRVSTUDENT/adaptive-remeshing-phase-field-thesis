#!/usr/bin/env python3
"""Build complete local stop harvest for Case2 V1.3 R3 job 1432739."""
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
RAW=H/"final_1432739_case2_v13_r3_raw"; RD=next(RAW.glob("scratchtemp/pr21vyci/runs/*")); OUT=H/"final_1432739_case2_v13_r3"; OUT.mkdir(parents=True,exist_ok=True)
R2F=H/"final_1432737_case2_v13_r2"
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def J(p): return json.loads(Path(p).read_text(encoding="utf-8",errors="replace"))
# copy root + cycle3 files
rootmap={"checkpoint.json":"checkpoint.json","run_summary.json":"run_summary.json","full_history.json":"full_history.json","full_history.csv":"root_full_history.csv","cost_accounting.json":"cost_accounting.json","cycle_cost_breakdown.json":"cycle_cost_breakdown.json","cycle_cost_breakdown.csv":"root_cycle_cost_breakdown.csv","driver.log.jsonl":"driver.log.jsonl","config_snapshot.json":"config_snapshot.json","manifest.json":"manifest.json"}
for a,b in rootmap.items(): shutil.copy2(RD/a,OUT/b)
att=RD/"attempts/cycle03_att01_h0_r2"
for a,b in {"prepare_meta.json":"c3_prepare_meta.json","v1_3_locality_audit.json":"c3_v1_3_locality_audit.json","v1_1_stop_and_accept_live_metrics.json":"c3_live_metrics_feed.json","mesh_damage_snapshot.json":"c3_mesh_damage_snapshot.json","rf_u_increments.csv":"c3_rf_u_increments.csv","uel_energy_balance.csv":"c3_uel_energy_balance.csv"}.items():
 shutil.copy2(att/a,OUT/b)
log=[json.loads(l) for l in (OUT/"driver.log.jsonl").read_text(encoding="utf-8",errors="replace").splitlines() if l.strip().startswith("{")]
stop_ev=[r for r in log if r.get("event")=="stop_preprocessing_failure_preserve_for_review" and r.get("cycle")==4][-1]
fail_text=str(stop_ev.get("failure_reason") or "")
# extract center_details from repr text
import ast
ctxt=fail_text.split("center_details=",1)[1].rsplit(")",1)[0] if "center_details=" in fail_text else "[]"
try: centers=ast.literal_eval(ctxt)
except Exception: centers=[]
(OUT/"c4_local_patch_h_guard_failure.json").write_text(json.dumps({"schema":"V1_3_R3_CYCLE4_LOCAL_PATCH_FAILURE_V1","attempt_id":stop_ev.get("attempt_id"),"cycle":4,"event":stop_ev.get("event"),"failure_reason":fail_text,"center_details":centers,"driver_log_seq":stop_ev.get("seq")},indent=2,ensure_ascii=False)+"\n",encoding="utf-8",newline="\n")
# cumulative RF-u from 0,0
r2cum=R2F/"C2_V1_3_R2_1432737_RF_u_FROM_0_0_WITH_DONOR_RAW.csv"; r3raw=att/"rf_u_increments.csv"
r2rows=list(csv.DictReader(r2cum.open(encoding="utf-8"))); r3rows=list(csv.DictReader(r3raw.open(encoding="utf-8")))
cum=OUT/"C2_V1_3_R3_1432739_RF_u_FROM_0_0_WITH_DONOR_RAW.csv"
with cum.open("w",encoding="utf-8",newline="") as f:
 w=csv.writer(f); w.writerow(["source","cycle","attempt_id","status","step","increment","u2_mm","rf2_kN"])
 for r in r2rows: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["status"],r["step"],r["increment"],r["u2_mm"],r["rf2_kN"]])
 for r in r3rows: w.writerow(["R3_ACCEPTED_CYCLE3_RAW",3,"cycle03_att01_h0_r2","ACCEPTED",r["step"],r["increment"],r["u2_mm"],r["rf2_kN"]])
# snapshot + renderer
snap=J(OUT/"c3_mesh_damage_snapshot.json"); cfg=J(OUT/"config_snapshot.json"); cfg=cfg.get("config",cfg); loc=J(OUT/"c3_v1_3_locality_audit.json")
nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}; d_elem={int(x[0]):float(x[1]) for x in snap["d_elem"]}
edges=set()
for c in list(quads.values())+list(tris.values()):
 for k in range(len(c)):
  a,b=c[k],c[(k+1)%len(c)]; edges.add((a,b) if a<b else (b,a))
g=cfg["geometry"]; pb=[float(x) for x in g["plate_bounds"]]; holes=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in g.get("voids") or []]
if not holes and g.get("hole_center") is not None: holes=[(float(g["hole_center"][0]),float(g["hole_center"][1]),float(g["hole_radius"]))]
def render_mesh(kind):
 fig,ax=plt.subplots(figsize=(13.6,11),dpi=130)
 if kind=="mesh_only":
  ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#222222",linewidths=.10,antialiased=False))
 else:
  polys=[[nodes[n] for n in c] for c in list(quads.values())+list(tris.values())]; vals=np.array([d_elem.get(eid,0.0) for eid in list(quads.keys())+list(tris.keys())],float)
  pc=PolyCollection(polys,array=vals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",antialiased=False); ax.add_collection(pc); plt.colorbar(pc,ax=ax,label="Phase-field damage d",fraction=.035,pad=.02)
 for hx,hy,hr in holes: ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor="#1f77b4",lw=1.3,ls="--"))
 ax.set_xlim(pb[0],pb[1]); ax.set_ylim(pb[2],pb[3]); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
 ax.set_title(f"Case2 V1.3 R3 job1432739 — accepted cycle3 ACCEPTED CAP_GOVERNED — {kind.replace('_',' ')} | 9,039 elems | u2={snap['u2_mm']:.8f} mm | endpoint RF2={snap['rf2_kN']:.6f} kN | locality ok unexplained=0",fontsize=10.5)
 p=OUT/f"C2_V1_3_R3_1432739_CYCLE03_ACCEPTED_{kind}.png"; fig.tight_layout(); fig.savefig(p); plt.close(fig); return p
img_mesh=render_mesh("mesh_only"); img_dam=render_mesh("damage_only")
# RF-u plot
crows=list(csv.DictReader(cum.open(encoding="utf-8"))); xs=[float(r["u2_mm"]) for r in crows]; ys=[float(r["rf2_kN"]) for r in crows]
peak_idx=max(range(len(ys)),key=lambda i:ys[i]); peak_y=ys[peak_idx]; fixed=0.544716
fig,ax=plt.subplots(figsize=(12,6.5),dpi=140); ax.plot(xs,ys,color="#1f77b4",lw=1.4,label="Case2 V1.3 R3 1432739 cumulative RF-u from (0,0) incl. donor + cycles1-3 raw increments")
ax.axhline(fixed,color="#444444",ls="--",lw=1.0,label="fixed reference peak 0.544716 kN"); ax.axhline(peak_y,color="#d62728",ls=":",lw=1.0,label=f"complete peak {peak_y:.6f} kN at u2={xs[peak_idx]:.6f} mm (cycle2)")
ax.set_xlabel("u2 (mm)"); ax.set_ylabel("RF2 (kN)"); ax.set_title(f"Case2 V1.3 R3 job1432739 — cumulative RF-u from (0,0), {len(crows)} rows; accepted cycles=3; stopped FAILED_PREPROCESSING cycle4 local-patch guard",fontsize=10.5); ax.grid(True,alpha=.25); ax.legend(fontsize=8); fig.tight_layout(); img_rfu=OUT/"C2_V1_3_R3_1432739_RF_u_FROM_0_0.png"; fig.savefig(img_rfu); plt.close(fig)
# local patch center failure plot on cycle3 mesh zoom near slit
fig,ax=plt.subplots(figsize=(12,8),dpi=140); ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#222222",linewidths=.25,antialiased=False))
for cd in centers:
 x,y=cd.get("center",[0,0]); st=cd.get("status"); col={"COVERED":"#2ca02c","EXPLICIT_GEOMETRY_EXEMPT":"#1f77b4","UNCOVERED_NO_REMEDY":"#d62728"}.get(st,"#777777"); ax.scatter([x],[y],s=55 if st=="UNCOVERED_NO_REMEDY" else 30,color=col,edgecolor="white",linewidth=.5,zorder=10,label=st)
ax.axhspan(0.499,0.501,color="#d62728",alpha=.18,label="slit opening faces y=0.499/0.501")
ax.set_xlim(0.44,0.82); ax.set_ylim(0.46,0.70); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
ax.set_title("Case2 V1.3 R3 1432739 cycle4 local-patch h guard — 13 centers: 11 COVERED, 1 HOLE EXEMPT, 1 UNCOVERED in slit opening [0.477132,0.499733] (0.000733 mm from material)",fontsize=10)
handles,labels=ax.get_legend_handles_labels(); uniq={l:h for h,l in zip(handles,labels)}; ax.legend(uniq.values(),uniq.keys(),fontsize=8,loc="best"); fig.tight_layout(); img_c4=OUT/"C4_LOCAL_PATCH_CENTERS_FAILURE_1432739.png"; fig.savefig(img_c4); plt.close(fig)
# metrics
rs=J(OUT/"run_summary.json"); ca=J(OUT/"cost_accounting.json")["totals"]; cb=J(OUT/"cycle_cost_breakdown.json")["totals"]; hist=J(OUT/"full_history.json")["rows"]; feed=J(OUT/"c3_live_metrics_feed.json"); fobs=feed.get("observations") or []
pm=J(OUT/"c3_prepare_meta.json"); hr=(pm.get("refinement") or {}).get("v1_1_start_headroom_audit") or {}; hrs=hr.get("attempts") or []
repeats=[]
for a in hrs[:3]:
 en=a.get("enlargement") or {}; dirs=en.get("sector_directions") or []
 repeats.append({"repeat":a.get("repeat_index"),"elems":a.get("elems"),"d50_l0":(a.get("hotspots") or [{}])[0].get("d50_l0"),"d30_l0":(a.get("hotspots") or [{}])[0].get("d30_l0"),"minimum_headroom_ok":a.get("minimum_headroom_ok"),"headroom_ok":a.get("headroom_ok"),"enlargement":{"headroom_before_l0":en.get("headroom_before_l0"),"headroom_after_l0":en.get("headroom_after_l0"),"headroom_nondecreasing":en.get("headroom_nondecreasing"),"headroom_changed":en.get("headroom_changed"),"refined_area_after_mm2":en.get("refined_area_after_mm2"),"elems_before":en.get("elems_before"),"elems_after":en.get("elems_after"),"sector_union_count":en.get("sector_union_count"),"sector_union_extent":en.get("sector_union_extent"),"front_extent_summary":en.get("front_extent_summary"),"sector_directions":dirs}})
cycle3=next(r for r in hist if r.get("cycle")==3 and r.get("accepted"))
cycle4=next(r for r in hist if r.get("cycle")==4)
u2_c2=0.0059401429; u2_c3=float(rs.get("donor_u2_mm")); adv3=u2_c3-u2_c2; adv_total=0.0009+(0.0059401429-0.0051651429)+adv3
fixed=0.544716; complete_peak=float(rs["complete_peak_rf2_kN"]); final_rf=float(rs["final_rf2_kN"])
report={
 "schema":"V1_3_R3_1432739_STOP_HARVEST_20270102_V1","job_id":"1432739.mmaster02","model_used":"DeepSeek coordinator; no free subagents used for this harvest",
 "pbs":{"requested":"1 node / 1 CPU / 64 GB / 168 h / longq","submission_time":"2027-01-02T11:02:30+01","terminal_qstat_available":False,"terminal_note":"Job no longer present in qstat at 12:42 check; PBS scheduler post-exit record not observable via qstat. Driver run_summary is terminal FAILED_PREPROCESSING.","memory_observed_qstat_f":"2210280 kb at 30 min","cpupercent_observed":"149%","cput_observed":"00:36:36 at 30 min","walltime_observed_30min":"00:30:26"},
 "driver_status":"FAILED_PREPROCESSING","phase":rs.get("phase"),"termination_reason":rs.get("termination_reason"),"accepted_cycles":rs.get("accepted_cycles"),"last_accepted_cycle":rs.get("last_accepted_cycle"),"last_accepted_label":rs.get("last_accepted_label"),"severance_achieved":rs.get("severance_achieved"),"severed":rs.get("severance_achieved"),"stopped_failed":True,
 "stopping_event":{"cycle":4,"attempt_id":"cycle04_att01_h0_r2","status":"REJECTED_COVERAGE_GUARD","rejection_reason_logged":"COVERAGE_GUARD_METRICS_MISSING","failure":"LOCAL_PATCH_H_GUARD_UNSATISFIED","centers":13,"covered":11,"exempt":1,"uncovered":1,"h_allowed_mm":0.00375,"max_min_h_at_centers_mm":0.0026424511378661613,"iterations_used":3,"cap":14,"uncovered_center_xy":[0.477132353983317,0.49973290902642703],"geometry_diagnosis":"Slit opening mesh faces are y=0.499 and y=0.501; center y=0.499733 lies 0.000733 mm above lower slit face and 0.000733 mm from any element, inside void. Nominal SLIT_BOUNDARY exemption checks |y-slit_y|<=1e-5 (0.000267 mm from centerline), so it did not exempt. Neighbor covered centers all have min h<=0.002642<0.00375; no material coverage defect.","solver_wall_sec":0.0,"driver_wall_sec":82.406673,"preprocessing_sec":82.395008},
 "cycle3_accepted":{"cycle":3,"attempt_id":"cycle03_att01_h0_r2","status":cycle3.get("status"),"advance_mm":cycle3.get("advance_mm"),"u2_start_mm":u2_c2,"u2_end_mm":u2_c3,"final_rf2_kN":final_rf,"peak_rf2_kN":complete_peak,"complete_peak_location":rs.get("complete_peak_location"),"complete_peak_note":"complete peak remains cycle2 inherited peak 0.55246385 kN; cycle3 periodic/raw max 0.5015354 kN; cycle3 endpoint 0.46185131 kN = 83.5985% complete peak","final_rf2_pct_of_peak":rs.get("final_rf2_pct_of_peak"),"peak_pct_of_fixed_0p544716":round(100*complete_peak/fixed,4),"cycle_cap_reason":cycle3.get("cycle_cap_reason"),"cap_governed":True,"healing_d":0,"healing_h":0,"snaps_accepted":0,"rejected_in_cycle":0,"solver_wall_sec":cycle3.get("solver_wall_sec"),"driver_wall_sec":cycle3.get("driver_wall_sec"),"monitoring_overhead_live_feed_sec":feed.get("monitoring_overhead_sec"),"monitoring_overhead_cost_rollup_sec":cycle3.get("monitoring_overhead_sec"),"elems":cycle3.get("elems"),"refined_area_mm2":loc.get("refined_area_mm2"),"elements_by_zone":loc.get("elements_by_zone"),"locality_ok":loc.get("locality_ok"),"unexplained_fine_elements_count":loc.get("unexplained_fine_elements_count"),"fine_h_le_l0_half_elements":loc.get("fine_h_le_l0_half_elements"),"fine_inside_required_pct":loc.get("fine_inside_required_pct"),"tip_xy_mm":snap.get("tip_xy_mm"),"sector_headroom_repeats":repeats,"headroom_prepare_applied":hr.get("applied"),"headroom_minimum_only_accepted":hr.get("minimum_only_accepted"),"preferred_target_l0_mult":hr.get("preferred_target_l0_mult"),"minimum_headroom_l0_mult":hr.get("minimum_headroom_l0_mult"),"live_feed":{"observations":len(fobs),"probes":feed.get("probe_count"),"overhead_sec":feed.get("monitoring_overhead_sec"),"rf2_periodic_max":max(float(o.get("rf2_kN")) for o in fobs if o.get("rf2_kN") is not None),"rf2_last":fobs[-1].get("rf2_kN") if fobs else None,"u2_last":fobs[-1].get("u2_mm") if fobs else None,"intervals":sorted(set(round(float(o.get("next_probe_interval_sec")),4) for o in fobs if o.get("next_probe_interval_sec") is not None))}},
 "cycle1_cycle2_inherited":{"cycle1":{"status":"ACCEPTED","cap_governed":True,"advance_mm":0.0009,"u2_mm":0.0051651429,"peak_rf2_kN":0.54693609,"elems":5324},"cycle2":{"status":"ACCEPTED_STOP_AND_ACCEPT","advance_mm":0.000775,"u2_mm":0.0059401429,"peak_rf2_kN":0.55246385,"elems":6613}},
 "trigger_cap":{"trigger_stop_accepted_count":1,"trigger_stop_cycle":2,"cap_governed_accepted_count":2,"cap_governed_cycles":[1,3]},
 "rejections":{"cycle_attempts_total":4,"accepted_cycle_attempts":3,"rejected_cycle_attempts":1,"rejected_share_pct_attempts":25.0,"rejected_attempt_ids":["cycle04_att01_h0_r2"],"rejected_status":cycle4.get("status"),"rejected_solver_wall_sec":ca.get("rejected_solver_wall_sec"),"rejected_preprocessing_sec":cb.get("rejected_preprocessing_sec")},
 "healing_snaps":{"cycle1_healing_d":0,"cycle1_healing_h":0,"cycle2_healing_d":0,"cycle2_healing_h":0,"cycle3_healing_d":0,"cycle3_healing_h":0,"accepted_snaps":0,"snap_exception_evaluated":sum(1 for r in log if r.get("event")=="snap_exception_evaluated"),"documented_snap_evaluated":sum(1 for r in log if r.get("event")=="documented_snap_accept_evaluated")},
 "cost":{"accepted_solver_wall_sec":ca.get("accepted_solver_wall_sec"),"coarse_donor_solver_wall_sec":ca.get("coarse_donor_solver_wall_sec"),"rejected_solver_wall_sec":ca.get("rejected_solver_wall_sec"),"total_solver_wall_sec_incl_rejected":ca.get("total_solver_wall_sec_incl_rejected"),"monitoring_overhead_sec_cost_rollup":ca.get("monitoring_overhead_sec_total"),"cycle3_monitoring_overhead_live_sec":feed.get("monitoring_overhead_sec"),"monitoring_rollup_disclosure":"R3 cost/history rollup records only cycle2 monitoring overhead 84.189 s; cycle3 live producer overhead 367.622 s (140 obs/274 probes) is disclosed and not included in 84.189 s rollup.","total_solver_plus_monitoring_sec":ca.get("total_solver_plus_monitoring_sec"),"total_driver_wall_sec":ca.get("total_driver_wall_sec"),"total_driver_wall_min":ca.get("total_driver_wall_min"),"total_preprocessing_sec":cb.get("total_preprocessing_sec"),"accepted_preprocessing_sec":cb.get("accepted_preprocessing_sec"),"rejected_preprocessing_sec":cb.get("rejected_preprocessing_sec"),"total_postprocess_sec":cb.get("total_postprocess_sec"),"rejected_share_cost_pct":cb.get("rejected_share_pct"),"total_increments":cb.get("total_increments"),"total_iterations":cb.get("total_iterations"),"cycle_breakdown":J(OUT/"cycle_cost_breakdown.json").get("rows")},
 "advance_rate":{"accepted_advance_total_mm":adv_total,"accepted_advance_per_total_driver_hour_mm_per_h":round(adv_total/(ca["total_driver_wall_sec"]/3600.0),8),"accepted_advance_per_accepted_cycle_driver_hour_mm_per_h":round(adv_total/((377.655668+1278.779785+2001.671405)/3600.0),8),"accepted_cycles":3,"cycle3_advance_mm":adv3,"note":"Cycle1 inherited R1 CAP_GOVERNED; cycle2 inherited R2 STOP_AND_ACCEPT; R3 ran cycle3 ACCEPTED CAP_GOVERNED and stopped cycle4 preprocessing."},
 "comparison_to_references":{"fixed_reference_peak_kN":fixed,"v1_2_completed_severance":{"job_id":"1432721.mmaster02","accepted_cycles":25,"elems":21492,"total_driver_wall_min":301.33,"severed":True},"r3_vs_v1_2":{"elems_delta_pct":round(100.0*(9039.0/21492.0-1.0),3),"driver_wall_min":ca.get("total_driver_wall_min"),"note":"R3 accepted 3 cycles then stopped cycle4 preprocessing; not like-for-like completed severance."}},
 "rf_u":{"cumulative_csv":"C2_V1_3_R3_1432739_RF_u_FROM_0_0_WITH_DONOR_RAW.csv","rows":len(crows),"from":"(0,0)","includes":"donor raw + cycle1 R1 + cycle2 R2 + cycle3 R3 raw increments","raw_max_rf2_kN":max(float(r["rf2_kN"]) for r in crows),"raw_max_u2_mm":max(float(r["u2_mm"]) for r in crows),"cycle3_raw_rows":len(r3rows)},
 "images":{"mesh_only":str(img_mesh.relative_to(ROOT)).replace("\\","/"),"damage_only":str(img_dam.relative_to(ROOT)).replace("\\","/"),"rf_u_from_0_0":str(img_rfu.relative_to(ROOT)).replace("\\","/"),"cycle4_local_patch_centers":str(img_c4.relative_to(ROOT)).replace("\\","/")},
 "gate_decision":"FAILED_TRIAL_STOPPED_BEFORE_SEVERANCE; full Case3/Case1/Case4 remain BLOCKED; cycle4 local-patch slit-opening center requires generic geometry fix + offline gate before next Case2 trial",
 "next_generic_fix_required":{"defect":"cycle4 local patch center [0.477132,0.499733] generated inside physical slit opening between mesh faces y=0.499 and y=0.501; audit_local_patch_center_coverage SLIT_BOUNDARY exemption only accepts |y-slit_y|<=1e-5, leaving center UNCOVERED_NO_REMEDY despite no material coverage issue.","required":"Generic local-patch center geometry filter/exemption: drop or explicitly exempt centers inside physical slit/void opening derived from mesh/geometry gap (while keeping material h_target coverage strict); offline cycle3->cycle4 gate on preserved snapshot must cover 13/13 centers with 0 uncovered and monotonic headroom>2.5; producer unchanged."},
 "schema_hashes":{}}
for p in sorted(OUT.iterdir()):
 if p.is_file() and p.name!="HARVEST_REPORT_20270102.json": report["schema_hashes"][p.name]=sha(p)
(OUT/"HARVEST_REPORT_20270102.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8",newline="\n")
print("HARVEST_BUILT",OUT,"cumrows",len(crows),"accepted",rs.get("accepted_cycles"),"elems",cycle3.get("elems"),"u2",u2_c3,"finalRF",final_rf,"peak",complete_peak,"rej",report["rejections"]["rejected_share_pct_attempts"],"driver_min",ca.get("total_driver_wall_min"),"overhead_live",feed.get("monitoring_overhead_sec"),"centers",len(centers))
