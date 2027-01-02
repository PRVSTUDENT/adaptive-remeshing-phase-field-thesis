import csv,hashlib,json,re,subprocess
from pathlib import Path
import numpy as np, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.patches import Circle
from matplotlib.colors import Normalize
from PIL import Image, ImageDraw, ImageFont

ROOT=Path(r"D:\Master thesis\autonomous-driver-v1")
R=ROOT/"results/validation/adaptive_increment_controller_v1"
G=ROOT/".agents/scripts/Invoke-GuardedSsh.ps1"
RUNS={
 "1432721_case2_v12_r1":("/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_1_stop_accept_r2_lq64_entryq","C2_V12_1432721","Case2 V1.2 trigger-governed R1"),
 "1432720_surrogate_c3":("/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_surrogate_non_equivalent_v1_1_headroom_r1_lq64_entryq","C3_SURROGATE_1432720","NON-EQUIVALENT Case3 surrogate"),
 "1432672_case4_reduced":("/scratchtemp/pr21vyci/runs/mode1_autodrv_c4_v2d030_reduced_fresh_r1_lq64_entryq","C4_REDUCED_1432672","Reduced Case4"),
}
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def sh(cmd):
 r=subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",cmd,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(ROOT))
 return r.stdout
def J(p):
 try:return json.loads(Path(p).read_text(encoding="utf-8"))
 except Exception:return {}
allout=[]
for jid,(rd,prefix,label) in RUNS.items():
 d=R/("final_"+jid)
 # save final PBS qstat
 q=sh(f"qstat -x -f {jid.split('_')[0]}.mmaster02")
 (d/"PBS_QSTAT_X_F_FINAL.txt").write_text(q,encoding="utf-8")
 qst={k:(re.search(k+r"\s*=\s*(\S+)",q).group(1) if re.search(k+r"\s*=\s*(\S+)",q) else None) for k in ("job_state","Exit_status","resources_used.walltime","resources_used.cput","resources_used.mem","obittime")}
 rows=J(d/"full_history.json").get("rows") or []
 ca=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is True]
 rj=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is not True]
 acc=ca[-1]; rs=J(d/"run_summary.json"); cp=J(d/"checkpoint.json"); cost=J(d/"cost_accounting.json").get("totals") or {}
 rs_geom=J(d/"config_snapshot.json"); cfg=rs_geom.get("config",rs_geom); geom=cfg.get("geometry") or {}
 pltm=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in geom.get("voids") or []]
 if not pltm and geom.get("hole_center") is not None: pltm=[(float(geom["hole_center"][0]),float(geom["hole_center"][1]),float(geom["hole_radius"]))]
 # cumulative RF-u from all accepted attempts
 outcsv=d/(prefix+"_CYCLE"+str(acc.get("cycle"))+"_RF_u_FROM_0_0_RAW.csv")
 cr=[]
 with outcsv.open("w",newline="",encoding="utf-8") as fh:
  w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","status","step","increment","u2_mm","rf2_kN"])
  w.writerow(["ORIGIN_FROM_0_0",0,"ORIGIN","FROM_0_0",0,0,0.0,0.0])
  for r in ca:
   aid=r.get("attempt_id"); p=d/"attempts"/str(aid)/"rf_u_increments.csv"
   if not p.is_file(): continue
   with p.open(newline="",encoding="utf-8") as f:
    rd2=csv.DictReader(f)
    for x in rd2:
     w.writerow(["ACCEPTED_RAW",r.get("cycle"),aid,r.get("status"),x.get("step"),x.get("increment"),x.get("u2_mm"),x.get("rf2_kN")])
     try: cr.append((float(x.get("u2_mm") or 0),float(x.get("rf2_kN") or 0)))
     except Exception: pass
 # curve plot
 pngcurve=d/(prefix+"_CYCLE"+str(acc.get("cycle"))+"_RF_u_FROM_0_0.png")
 fig,ax=plt.subplots(figsize=(12,7),dpi=140)
 xs=[p[0] for p in cr]; ys=[p[1] for p in cr]
 ax.plot(xs,ys,lw=1.2,color="#0b3d91")
 ax.scatter([0],[0],color="black",s=18,zorder=5)
 ax.set_xlabel("Applied displacement u2 (mm)"); ax.set_ylabel("Reaction force RF2 (kN)")
 ax.set_title(f"{label} | job {jid.split('_')[0]} | {len(ca)} accepted cycles | RF-u from (0,0) raw accepted increments")
 ax.grid(alpha=.25); fig.tight_layout(); fig.savefig(pngcurve); plt.close(fig)
 # render mesh/damage images
 snaps=sorted(d.glob("attempt_*mesh_damage_snapshot.json")); snap_path=snaps[-1]; snap=J(snap_path)
 assert snap.get("attempt_id")==acc.get("attempt_id"),(jid,snap.get("attempt_id"),acc.get("attempt_id"))
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}; de={int(e[0]):max(0.,min(1.,float(e[1]))) for e in snap["d_elem"]}
 ne=len(quads)+len(tris); assert ne==int(acc.get("elems")),(jid,ne,acc.get("elems"))
 edges=set()
 for cc in list(quads.values())+list(tris.values()):
  for k in range(len(cc)): a,b=cc[k],cc[(k+1)%len(cc)]; edges.add((a,b) if a<b else (b,a))
 polys=[[nodes[n] for n in cc] for cc in list(quads.values())+list(tris.values())]; dvals=np.asarray([de.get(eid,0.) for eid in list(quads)+list(tris)],float)
 pb=geom.get("plate_bounds",[0,1,0,1]); title=f"{label} | job {jid.split('_')[0]} | FINAL ACCEPTED / COMPLETED_SEVERANCE cycle {acc.get('cycle')} ({acc.get('attempt_id')})"
 sub1=f"u2 {acc.get('u2_end_mm'):.9g} mm | RF2 {acc.get('rf2_end_kN'):.9g} kN = {acc.get('rf2_pct_of_peak'):.4f}% complete peak {acc.get('complete_peak_rf2_kN')} kN | endpoint peak {acc.get('endpoint_peak_rf2_kN')} kN | {ne:,} elements | healing d/h 0/0"
 sub2=f"severed cycle {acc.get('cycle')} | tip_max_x {acc.get('tip_max_x_mm')} | snaps total {sum(1 for r in ca if r.get('snap_exception_applied') or r.get('documented_snap_accept'))} | raw CSV {outcsv.name}"
 imgs=[]
 for kind in ("mesh_only","damage_only"):
  fig=Figure(figsize=(14.4,11.6),dpi=125,facecolor="white"); canvas=FigureCanvasAgg(fig); ax=fig.add_axes([.12,.08,.66,.76]); ax.set_xlim(float(pb[0]),float(pb[1])); ax.set_ylim(float(pb[2]),float(pb[3])); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)"); ax.set_ylabel("y (mm)")
  fig.text(.5,.975,title,"center" if False else None,ha="center",va="center",fontsize=10.5,fontweight="bold") if False else fig.text(.5,.972,title+" — "+("MESH ONLY" if kind=="mesh_only" else "DAMAGE ONLY"),ha="center",va="center",fontsize=10.5,fontweight="bold")
  fig.text(.5,.944,sub1,ha="center",va="center",fontsize=8.4); fig.text(.5,.919,sub2,ha="center",va="center",fontsize=7.6,color="#333333")
  if kind=="mesh_only":
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#202020",linewidths=.06 if len(edges)>25000 else .08,antialiased=False))
   [ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor="#1f77b4",linewidth=1.0,ls="--")) for hx,hy,hr in pltm]
   ax.set_title("MESH ONLY",fontsize=11)
  else:
   pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0.,1.),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc)
   [ax.add_patch(Circle((hx,hy),hr,facecolor="white",edgecolor="none")) for hx,hy,hr in pltm]
   cax=fig.add_axes([.81,.08,.016,.76]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,.2,.4,.6,.8,1.]); cb.set_label("Phase-field damage d (inferno 0-1)"); ax.set_title("DAMAGE ONLY (inferno 0-1)",fontsize=11)
  outp=d/(prefix+"_CYCLE"+str(acc.get("cycle"))+"_"+kind+".png"); canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs.append({"kind":kind,"path":str(outp.relative_to(ROOT)).replace("\\","/"),"sha256":sha(outp),"caption":title+" | "+sub1+" | "+sub2})
 # accepted sum check
 acc_solver_sum=sum(float(r.get("solver_wall_sec") or 0) for r in ca)
 triggers=[r for r in ca if r.get("stop_and_accept_triggered") or r.get("status")=="ACCEPTED_STOP_AND_ACCEPT"]
 caps=[r for r in ca if r.get("cap_governed") or r.get("cycle_cap_reason")=="CAP_GOVERNED"]
 snaps_acc=[r for r in ca if r.get("snap_exception_applied") or r.get("documented_snap_accept")]
 total_solver_plus_mon=float(cost.get("total_solver_wall_sec_incl_rejected") or 0)+float(cost.get("monitoring_overhead_sec_total") or 0)
 report={
  "schema":"FINAL_OVERNIGHT_HARVEST_REPORT_20270102_V1","job_id":jid.split("_")[0]+".mmaster02","case_label":label,"final_dir":str(d.relative_to(ROOT)).replace("\\","/"),
  "pbs_terminal":{**qst,"comment_tail":"see PBS_QSTAT_X_F_FINAL.txt"},"driver_status":rs.get("status"),"termination_reason":rs.get("termination_reason"),"severed":bool(rs.get("severance_achieved")),"stopped_failed":False,
  "accepted_cycles":len(ca),"attempts":len(ca)+len(rj),"current_cycle_checkpoint":cp.get("current_cycle"),"last_accepted_attempt":acc.get("attempt_id"),"last_accepted_status":acc.get("status"),
  "peaks_kN":{"complete":rs.get("complete_peak_rf2_kN"),"endpoint":rs.get("endpoint_peak_rf2_kN"),"endpoint_pct_complete":rs.get("endpoint_peak_pct_of_complete_peak")},
  "terminal":{"u2_mm":acc.get("u2_end_mm"),"rf2_kN":acc.get("rf2_end_kN"),"rf2_pct_of_peak":acc.get("rf2_pct_of_peak"),"elem_count":acc.get("elems"),"q4":acc.get("q4"),"t3":acc.get("t3"),"nodes":acc.get("n_nodes"),"primary_tip_xy_mm":[acc.get("primary_tip_x_mm"),acc.get("primary_tip_y_mm")],"tip_max_x_mm":acc.get("tip_max_x_mm"),"severance_reached":acc.get("severance_reached"),"snap_reasons":acc.get("snap_exception_reasons")},
  "path_exit":{"primary_tip_xy_mm":[acc.get("primary_tip_x_mm"),acc.get("primary_tip_y_mm")],"tip_max_x_mm":acc.get("tip_max_x_mm"),"tip_to_hole_rim_mm":acc.get("tip_to_hole_rim_mm"),"holes":pltm,"note":"tip_max_x reaches right specimen boundary at severance; primary tip component may remain at hole rim"},
  "trigger_cap":{"trigger_count":len(triggers),"cap_governed_count":len(caps),"trigger_cycles":[r.get("cycle") for r in triggers],"cap_governed_cycles":[r.get("cycle") for r in caps],"legacy_job_no_stop_accept_trigger":len(triggers)==0 and len(caps)==0},
  "rejections":{"count":len(rj),"attempt_share_pct":round(100*len(rj)/max(1,len(ca)+len(rj)),2),"rejected_solver_wall_sec":cost.get("rejected_solver_wall_sec"),"rejected_cost_share_pct":round(100*float(cost.get("rejected_solver_wall_sec") or 0)/max(1e-9,float(cost.get("total_solver_wall_sec_incl_rejected") or 1)),2),"details":[{"cycle":r.get("cycle"),"attempt_id":r.get("attempt_id"),"status":r.get("status"),"reasons":r.get("rejection_reasons"),"advance_mm":r.get("advance_mm"),"halving_level":r.get("halving_level"),"donor_attempt_id":r.get("donor_attempt_id"),"elems":r.get("elems")} for r in rj]},
  "healing_snaps":{"d_healing_count_total":sum(int(r.get("d_healing_count") or 0) for r in ca),"h_healing_count_total":sum(int(r.get("h_healing_count") or 0) for r in ca),"snap_count":len(snaps_acc),"snap_cycles":[r.get("cycle") for r in snaps_acc],"snap_reasons":[{"cycle":r.get("cycle"),"attempt_id":r.get("attempt_id"),"status":r.get("status"),"reasons":r.get("snap_exception_reasons")} for r in snaps_acc]},
  "cost":{"accepted_solver_wall_sec_rollup":cost.get("accepted_solver_wall_sec"),"accepted_solver_wall_sec_history_sum":round(acc_solver_sum,3),"accepted_cost_attempts_count":cost.get("accepted_cycle_attempts_count"),"coarse_donor_solver_wall_sec":cost.get("coarse_donor_solver_wall_sec"),"rejected_solver_wall_sec":cost.get("rejected_solver_wall_sec"),"total_solver_wall_sec_incl_rejected":cost.get("total_solver_wall_sec_incl_rejected"),"monitoring_overhead_sec":cost.get("monitoring_overhead_sec_total"),"total_solver_plus_monitoring_sec":round(total_solver_plus_mon,3),"total_driver_wall_sec":cost.get("total_driver_wall_sec"),"total_driver_wall_min":cost.get("total_driver_wall_min"),"cost_rollup_discrepancy":"see accepted_cost_attempts_count vs accepted_cycles; history sum disclosed"},
  "rf_u":{"raw_accepted_csv":str(outcsv.relative_to(ROOT)).replace("\\","/"),"sha256":sha(outcsv),"rows":len(cr)+1,"from_0_0":True,"raw_attempt_csv_dir":str((d/"attempts").relative_to(ROOT)).replace("\\","/"),"plot":str(pngcurve.relative_to(ROOT)).replace("\\","/"),"plot_sha256":sha(pngcurve)},
  "images":imgs,"snapshot_path":str(snap_path.relative_to(ROOT)).replace("\\","/"),"snapshot_sha256":sha(snap_path),
  "raw_files_sha256":{fn:sha(d/fn) for fn in ("checkpoint.json","full_history.json","cost_accounting.json","cycle_cost_breakdown.json","run_summary.json","config_snapshot.json") if (d/fn).is_file()},
 }
 (d/"HARVEST_REPORT_20270102.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8",newline="\n")
 allout.append(report)
 print("BUILT",jid,"accepted",len(ca),"rej",len(rj),"trig",len(triggers),"cap",len(caps),"snaps",len(snaps_acc),"images",len(imgs),"csvrows",len(cr)+1,"acc_solver_sum",round(acc_solver_sum,3),"rollup",cost.get("accepted_solver_wall_sec"))
# combined composite 3x2
tiles=[]
for rep in allout:
 for im in rep["images"]: tiles.append((Image.open(ROOT/im["path"]).convert("RGB"),im["caption"].split(" | ")[0]+" — "+im["kind"]))
w=max(im.width for im,_ in tiles); h=max(im.height for im,_ in tiles); hdr=44; pad=12
W=2*w+3*pad; H=3*(h+hdr)+4*pad
comp=Image.new("RGB",(W,H),(255,255,255)); dr=ImageDraw.Draw(comp)
try: font=ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf",18)
except Exception: font=ImageFont.load_default()
for idx,(im,cap) in enumerate(tiles):
 r=idx//2; c=idx%2; x=pad+c*(w+pad); y=pad+r*(h+hdr+pad)
 dr.text((x,y+8),cap[:120],fill=(0,0,0),font=font); comp.paste(im,(x,y+hdr))
compp=R/"FINAL_OVERNIGHT_3JOB_3x2_COMPOSITE_20270102.png"; comp.save(compp,optimize=True)
manifest={"schema":"FINAL_OVERNIGHT_HARVEST_MANIFEST_20270102_V1","date":"2027-01-02","jobs":[{ "job_id":r["job_id"],"report":str((R/("final_"+next(j for j in RUNS if j.split('_')[0]==r["job_id"].split('.')[0]))/"HARVEST_REPORT_20270102.json").relative_to(ROOT)).replace("\\","/"),"images":r["images"],"rf_u":r["rf_u"]} for r in allout],"composite":{"path":str(compp.relative_to(ROOT)).replace("\\","/"),"sha256":sha(compp),"order":"C2 mesh,C2 damage / surrogate mesh,surrogate damage / C4 mesh,C4 damage"},"combined_report":"results/validation/adaptive_increment_controller_v1/FINAL_OVERNIGHT_HARVEST_20270102.json"}
(R/"FINAL_OVERNIGHT_HARVEST_MANIFEST_20270102.json").write_text(json.dumps(manifest,indent=2,ensure_ascii=False)+"\n",encoding="utf-8",newline="\n")
(R/"FINAL_OVERNIGHT_HARVEST_20270102.json").write_text(json.dumps({"schema":"FINAL_OVERNIGHT_HARVEST_COMBINED_20270102_V1","jobs":allout,"composite":manifest["composite"],"note":"All three jobs exited F Exit0 COMPLETED_SEVERANCE. No resubmission performed."},indent=2,ensure_ascii=False)+"\n",encoding="utf-8",newline="\n")
print("DONE composite",compp.stat().st_size,sha(compp))
