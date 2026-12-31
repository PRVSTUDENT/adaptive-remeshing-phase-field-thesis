import csv,gzip,hashlib,json,re,textwrap
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.patches import Circle,Rectangle
from matplotlib.colors import Normalize
from PIL import Image
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"; O=BASE/"harvest_1432575_20261231"; OUT=BASE/"final_1432575_harvest_20261231"; OUT.mkdir(parents=True,exist_ok=True)
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def render(snap,cfg,out,prefix,title,sub1,sub2):
 geom=cfg["geometry"]; pb=geom.get("plate_bounds",[0,1,0,1]); holes=[(float(v["x"]),float(v["y"]),float(v["r"])) for v in geom.get("voids") or []]
 if not holes and geom.get("hole_center") is not None: holes=[(float(geom["hole_center"][0]),float(geom["hole_center"][1]),float(geom["hole_radius"]))]
 nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; quads={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; tris={int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]}; de={int(e[0]):max(0.,min(1.,float(e[1]))) for e in snap["d_elem"]}; edges=set()
 for cc in list(quads.values())+list(tris.values()):
  for k in range(len(cc)): a,b=cc[k],cc[(k+1)%len(cc)]; edges.add((a,b) if a<b else (b,a))
 polys=[[nodes[n] for n in cc] for cc in list(quads.values())+list(tris.values())]; dvals=np.asarray([de.get(eid,0.) for eid in list(quads)+list(tris)],float); imgs=[]
 for kind in ("mesh_only","damage_only"):
  w,h=pb[1]-pb[0],pb[3]-pb[2]; fig=Figure(figsize=(14.4,11.6),dpi=125,facecolor="white"); canvas=FigureCanvasAgg(fig); l1=f"{title} — {'MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY'}"
  fig.text(.5,.972,l1,ha='center',va='center',fontsize=12.4,fontweight='bold',color="#111111"); fig.text(.5,.943,sub1,ha='center',va='center',fontsize=8.8); fig.text(.5,.916,sub2,ha='center',va='center',fontsize=8.4,color="#333333")
  axrect=[.15,.09,.62,.79]; ax=fig.add_axes(axrect); ax.set_xlim(float(pb[0]),float(pb[1])); ax.set_ylim(float(pb[2]),float(pb[3])); ax.set_aspect('equal',adjustable='box'); ax.set_xlabel('x (mm)'); ax.set_ylabel('y (mm)'); ax.set_title('MESH ONLY' if kind=='mesh_only' else 'DAMAGE ONLY (inferno 0–1)',fontsize=12)
  if kind=='mesh_only':
   ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors='#202020',linewidths=.09,antialiased=False)); [ax.add_patch(Circle((hx,hy),hr,fill=False,edgecolor='#1f77b4',linewidth=1.2,ls='--')) for hx,hy,hr in holes]
  else:
   pc=PolyCollection(polys,array=dvals,cmap='inferno',norm=Normalize(0.,1.),edgecolors='none',linewidths=0,antialiased=False); ax.add_collection(pc); [ax.add_patch(Circle((hx,hy),hr,facecolor='white',edgecolor='none')) for hx,hy,hr in holes]; cax=fig.add_axes([.82,axrect[1],.016,axrect[3]]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,.2,.4,.6,.8,1.]); cb.set_label('Phase-field damage d (inferno 0–1)')
  outp=out/(prefix+"_"+kind+".png"); canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); imgs.append({"kind":kind,"path":str(outp.relative_to(REPO)).replace("\\","/"),"sha256":sha(outp),"caption":l1+" | "+sub1+" | "+sub2}); print("WROTE",outp.name,outp.stat().st_size)
 return imgs
cfg=json.loads((O/"config_snapshot.json").read_text()); cfg=cfg.get("config",cfg); snap=json.loads((O/"accepted_snapshot.json").read_text()); pm=json.loads((O/"accepted_prepare_meta.json").read_text()); red=(pm.get("refinement") or {}).get("reduced_refinement") or {}; zones=red.get("zone_elem_counts") or {}; bud=(pm.get("refinement") or {}).get("element_budget") or {}; hist=json.loads((O/"full_history.json").read_text())["rows"]
assert snap.get("cycle")==9 and snap.get("attempt_id")=="cycle09_att02_h0"; n=len(snap["quads"])+len(snap["tris"]); assert n==12982
acc_utc=None
for line in (O/"driver.log.jsonl").read_text(encoding="utf-8").splitlines():
 try:
  e=json.loads(line)
  if e.get("event")=="attempt_accepted" and int(e.get("cycle") or 0)==9: acc_utc=e.get("utc"); break
 except Exception: pass
t="Job 1432575 Predictive V2 Case 2 — FINAL ACCEPTED / COMPLETE SEVERANCE Cycle 9 Attempt 2 h0 (snap exception)"
s1=f"u2 0.00806981 mm · RF2 0.000351111 kN = 0.0624% complete-solver peak 0.56245789 kN (0.0674% retained 0.52066708 kN) · {n:,} elems · healing 0/0 · snap -14.7120%"
s2=f"Right-edge exit x=1.0 (tip (1.0, 0.62)); accepted {acc_utc or 'cycle9'} · budget within_target ({n:,}/14,000) · zones: core {zones.get('core',0)} wake {zones.get('wake',0)} annulus {zones.get('annulus',0)} strict {zones.get('strict_core_incident',0)} ring1 {zones.get('ring1',0)} ring2 {zones.get('ring2',0)} transition {zones.get('transition',0)} local_patch {zones.get('local_patch',0)} coarse {zones.get('outside_target_coarse',0)}"
imgs=render(snap,cfg,OUT,"C2_PREDICTIVE_V2_1432575_FINAL_CYCLE09_ATT02_ACCEPTED",t,s1,s2)
# assemble donor + accepted raw solver RF-u
def load_pts_fixed(p):
 rows=list(csv.DictReader(Path(p).open(encoding="utf-8"))); uk=next(k for k in ("u2_mm","u2_end_mm") if k in rows[0]); fk=next(k for k in ("rf2_kN","rf2_kn","rf2_end_kN") if k in rows[0]); return [(float(r[uk]),float(r[fk])) for r in rows]
donor=hist[0]; cutoff=int(donor.get("cutoff_inc") or 0); dr=json.load(gzip.open(O/"donor_odb_extract.json.gz","rt",encoding="utf-8")); meta=[]; cur=[]
for fr in dr.get("steps",[])[0].get("frames",[]):
 inc=int(fr.get("increment",0))
 if inc>cutoff: continue
 u=float(fr["rp_u"]["999999"][1]); rf=0.0 if inc==0 else float(fr["rp_rf"]["999999"][1]); step_digits=re.sub(r"\D","",str(fr.get("step") or "1")); step_i=int(step_digits) if step_digits else 1; cur.append((u,rf)); meta.append({"series":"current","cycle":0,"attempt_id":"coarse_donor","step":step_i,"increment":inc,"u2_mm":u,"rf2_kN":rf})
for r in sorted([x for x in hist if x.get("kind")=="CYCLE_ATTEMPT" and x.get("accepted")],key=lambda x:int(x.get("cycle") or 0)):
 aid=r["attempt_id"]
 for rr in csv.DictReader((O/"attempt_rfu"/(aid+".csv")).open(encoding="utf-8")):
  u=float(rr["u2_mm"]); rf=float(rr["rf2_kN"]); cur.append((u,rf)); meta.append({"series":"current","cycle":int(r["cycle"]),"attempt_id":aid,"step":int(rr["step"]),"increment":int(rr["increment"]),"u2_mm":u,"rf2_kN":rf})
fixed=load_pts_fixed(BASE/"c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv")
cpidx=max(range(len(cur)),key=lambda i:cur[i][1]); cpeak=cur[cpidx]; cpm=meta[cpidx]; cterm=cur[-1]; fpidx=max(range(len(fixed)),key=lambda i:fixed[i][1]); fpeak=fixed[fpidx]; fterm=fixed[-1]
cost=json.loads((O/"cost_accounting.json").read_text())["totals"]; total_sec=float(cost["total_driver_wall_sec"]); rej_sec=float(cost["rejected_solver_wall_sec"]); solve_sec=float(cost["total_solver_wall_sec_incl_rejected"]); rej_pct=100*rej_sec/solve_sec; retained=0.52066708
peak_diff_pct=100*(cpeak[1]-fpeak[1])/fpeak[1]; term_pct=100*cterm[1]/cpeak[1]; retained_term_pct=100*cterm[1]/retained; retained_diff_pct=100*(retained-fpeak[1])/fpeak[1]
# combined raw CSV from (0,0)
csvp=OUT/"C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_FROM_ZERO_20261231.csv"
with csvp.open("w",newline="",encoding="utf-8") as fh:
 w=csv.writer(fh); w.writerow(["series","cycle","attempt_id","step","increment","u2_mm","rf2_kN","point_index"])
 for i,m in enumerate(meta): w.writerow([m["series"],m["cycle"],m["attempt_id"],m["step"],m["increment"],f"{m['u2_mm']:.12g}",f"{m['rf2_kN']:.12g}",i])
 for i,(u,rf) in enumerate(fixed): w.writerow(["fixed","","","","",f"{u:.12g}",f"{rf:.12g}",i])
# figure
fig=Figure(figsize=(17.2,10.8),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
fig.text(.5,.972,"CASE 2 RF2 vs u2 — Predictive V2 1432575 vs Highly Refined Fixed Case 2 (1431472)",ha='center',va='center',fontsize=14.2,fontweight='bold')
fig.text(.5,.947,"Complete raw solver increment traces from (0,0), unsmoothed; real snap/staircase drops preserved; rejected attempts excluded from trajectory, rejected cost included",ha='center',va='center',fontsize=9.6,color="#333333")
ax=fig.add_axes([.06,.105,.585,.785]); ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.35,label=f"Highly Refined Fixed Case 2 (1431472) — raw increments ({len(fixed):,} pts)",zorder=2); ax.plot([p[0] for p in cur],[p[1] for p in cur],color="#d62728",lw=1.6,label=f"Predictive V2 1432575 — raw increments ({len(cur):,} pts)",zorder=3)
ax.scatter([fpeak[0]],[fpeak[1]],marker="o",s=80,facecolor="#111111",edgecolor="white",linewidth=.8,zorder=6); ax.scatter([cterm[0]],[cterm[1]],marker="X",s=100,color="#111111",zorder=6); ax.scatter([cpeak[0]],[cpeak[1]],marker="o",s=85,facecolor="#d62728",edgecolor="white",linewidth=.8,zorder=7); ax.scatter([cterm[0]],[cterm[1]],marker="X",s=105,color="#d62728",zorder=7)
ax.annotate(f"V2 peak c{cpm['cycle']} s{cpm['step']} i{cpm['increment']}\n{cpeak[1]:.8g} kN",xy=cpeak,xytext=(-28,-38),ha="right",textcoords="offset points",fontsize=7.8,color="#b30000",arrowprops=dict(arrowstyle="->",color="#b30000",lw=.9))
ax.annotate(f"Fixed peak\n{fpeak[1]:.8g} kN",xy=fpeak,xytext=(18,-58),ha="left",textcoords="offset points",fontsize=7.8,color="#111111",arrowprops=dict(arrowstyle="->",color="#111111",lw=.9))
ax.annotate(f"V2 terminal\n{cterm[1]:.8g} kN",xy=cterm,xytext=(-8,22),ha="right",textcoords="offset points",fontsize=7.8,color="#b30000",arrowprops=dict(arrowstyle="->",color="#b30000",lw=.9))
ax.annotate(f"Fixed terminal\n{fterm[1]:.8g} kN",xy=fterm,xytext=(-10,34),ha="right",textcoords="offset points",fontsize=7.8,color="#111111",arrowprops=dict(arrowstyle="->",color="#111111",lw=.9))
xmax=max(max(p[0] for p in cur),max(p[0] for p in fixed))*1.06; ymax=max(max(p[1] for p in cur),max(p[1] for p in fixed))*1.2; ax.set_xlim(0,xmax); ax.set_ylim(0,ymax); ax.grid(True,color="#d0d0d0",ls=":",lw=.65,alpha=.85); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9.5); ax.legend(loc="upper right",fontsize=8.2,framealpha=.94)
info=fig.add_axes([.665,.055,.325,.845]); info.axis("off"); info.set_xlim(0,1); info.set_ylim(0,1); info.add_patch(Rectangle((0,0),1,1,facecolor="#f7f7f7",edgecolor="#888888",lw=1.1,zorder=0))
lines=[("FINAL HARVEST METRICS",11.2,"bold","#111111"),("Current: Predictive V2 fresh Case 2 job 1432575",9.4,"bold","#b30000"),
 (f"• Complete accepted-solver peak {cpeak[1]:.8g} kN @ c{cpm['cycle']} {cpm['attempt_id']} s{cpm['step']} i{cpm['increment']}, u2 {cpeak[0]:.8g} mm",8.6,"normal","#b30000"),
 (f"• Endpoint/retained peak {retained:.8g} kN ({retained_diff_pct:+.4f}% vs fixed)",8.5,"normal","#b30000"),
 (f"• Terminal u2 {cterm[0]:.8g} mm, RF2 {cterm[1]:.8g} kN = {term_pct:.4f}% complete peak ({retained_term_pct:.4f}% retained peak)",8.5,"normal","#b30000"),
 (f"• Final elements {n:,}; max prepared {max(int(r.get('elems') or 0) for r in hist):,} (<=14,000)",8.5,"normal","#b30000"),
 (f"• Accepted cycles 9; rejected attempts 4; cycle attempts 13",8.5,"normal","#b30000"),
 (f"• Total driver cost {total_sec:,.3f} s = {total_sec/3600:.3f} h; solver incl. rejected {solve_sec:,.3f} s",8.5,"normal","#b30000"),
 (f"• Rejected solver {rej_sec:,.3f} s = {rej_pct:.2f}% of solver time (fail <=15%)",8.5,"normal","#b30000"),
 ("• Severance: COMPLETED_SEVERANCE; right-edge exit x=1.0; healing 0/0; snap -14.7120% at c9a2",8.3,"normal","#b30000"),
 ("",4,"normal","#111111"),("Fixed reference: Fixed Case 2 (1431472); 50,024 elements; 204,263 s (56:44:23)",8.9,"bold","#111111"),
 (f"• Peak u2 {fpeak[0]:.8g} mm, RF2 {fpeak[1]:.8g} kN; terminal RF2 {fterm[1]:.8g} kN = {100*fterm[1]/fpeak[1]:.4f}% peak",8.5,"normal","#111111"),
 ("",4,"normal","#111111"),("PEAK DIFFERENCE",9.6,"bold","#111111"),(f"Complete V2 peak − fixed = {cpeak[1]-fpeak[1]:+.8g} kN = {peak_diff_pct:+.4f}% (within 5%, but > reduced 3.2911% benchmark)",9.0,"bold","#111111"),
 ("",4,"normal","#111111"),("MARKERS: ● solver peak   ✖ terminal point",8.6,"bold","#111111"),("Raw data only; no smoothing; snap/staircase drops preserved. Rejected attempts excluded from physical trajectory; rejected cost included above.",8.0,"normal","#333333")]
y=.955
for txt,fs,fw,col in lines:
 if txt:
  for sub in (textwrap.wrap(txt,width=67) or [""]): info.text(.03,y,sub,ha="left",va="top",fontsize=fs,fontweight=fw,color=col); y-=(fs+1.3)/390.
 else: y-=.018
outp=OUT/"C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_OVERLAY_20261231.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
metrics={"schema":"C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_V1","date":"20261231","case_id":"case2","job_id":"1432575.mmaster02","state":"COMPLETED_SEVERANCE","current":{"title":"Predictive V2 fresh Case 2 job 1432575 (9 accepted cycles)","raw_solver_points":len(cur),"accepted_cycles":9,"complete_solver_peak":{"u2_mm":cpeak[0],"rf2_kN":cpeak[1],"cycle":cpm["cycle"],"attempt_id":cpm["attempt_id"],"step":cpm["step"],"increment":cpm["increment"]},"recorded_endpoint_peak_kN":retained,"terminal":{"u2_mm":cterm[0],"rf2_kN":cterm[1],"pct_of_complete_peak":term_pct,"pct_of_retained_peak":retained_term_pct},"final_elements":n,"max_prepared_elements":max(int(r.get("elems") or 0) for r in hist),"total_driver_cost_sec":total_sec,"total_driver_cost_h":total_sec/3600,"total_solver_cost_sec_incl_rejected":solve_sec,"rejected_solver_sec":rej_sec,"rejected_share_pct_of_solver":rej_pct,"accepted_attempts":8,"rejected_attempts":4,"healing":{"d":0,"h":0},"snap":{"applied":True,"reason":"RF2_HOLD_JUMP_-14.7120PCT_OUTSIDE_PM5PCT","cycle":9,"attempt_id":"cycle09_att02_h0"},"right_edge_exit":True,"tip_xy_mm":[1.0,0.62]},"fixed":{"title":"Highly Refined Fixed Case 2 (1431472)","curve_csv":str((BASE/"c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv").relative_to(REPO)).replace("\\","/"),"points":len(fixed),"peak":{"u2_mm":fpeak[0],"rf2_kN":fpeak[1]},"terminal":{"u2_mm":fterm[0],"rf2_kN":fterm[1],"pct_of_peak":100*fterm[1]/fpeak[1]},"final_elements":50024,"cost_sec":204263.0,"cost_note":"fixed PBS walltime 56:44:23 = 204,263 s"},"peak_difference":{"complete_solver_absolute_kN":cpeak[1]-fpeak[1],"complete_solver_percent_vs_fixed":peak_diff_pct,"recorded_endpoint_absolute_kN":retained-fpeak[1],"recorded_endpoint_percent_vs_fixed":retained_diff_pct},"combined_raw_csv":str(csvp.relative_to(REPO)).replace("\\","/"),"image":str(outp.relative_to(REPO)).replace("\\","/"),"raw_unsmoothed":True,"snap_staircase_preserved":True,"rejected_attempts_in_curve":False,"rejected_cost_included":True}
(OUT/"C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_METRICS_20261231.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8"); print("OVERLAY",outp.name,"curpts",len(cur),"cpeak",cpeak,"term",cterm,"peak_diff_pct",peak_diff_pct,"cost",total_sec,"rej_pct",rej_pct)
man={"schema":"C2_PREDICTIVE_V2_1432575_FINAL_HARVEST_IMAGES_MANIFEST_20261231","date":"20261231","job_id":"1432575.mmaster02","job_name":"PK_AUTODRV_C2_PREDICTIVE_V2_R1","state":"COMPLETED_SEVERANCE","cycle":9,"attempt_id":"cycle09_att02_h0","status":"ACCEPTED_SNAP_EXCEPTION","u2_mm":snap.get("u2_mm"),"rf2_kN":snap.get("rf2_kN"),"complete_solver_peak_kN":cpeak[1],"retained_peak_kN":retained,"rf2_pct_complete_peak":term_pct,"rf2_pct_retained_peak":retained_term_pct,"elems":n,"zone_elem_counts":zones,"element_budget":bud,"healing":{"d":0,"h":0},"snap_exception":{"applied":True,"reason":"RF2_HOLD_JUMP_-14.7120PCT_OUTSIDE_PM5PCT"},"right_edge_exit":{"tip_xy_mm":[1.0,0.62],"tip_max_x_mm":1.0},"snapshot_sha256":sha(O/"accepted_snapshot.json"),"config_sha256":sha(O/"config_snapshot.json"),"scale":{"damage_colormap":"inferno","min":0.0,"max":1.0,"field":"d_elem"},"images":imgs,"overlay":{"png":str(outp.relative_to(REPO)).replace("\\","/"),"sha256":sha(outp),"metrics":str((OUT/"C2_PREDICTIVE_V2_1432575_FINAL_RF_u_VS_FIXED_METRICS_20261231.json").relative_to(REPO)).replace("\\","/"),"csv":str(csvp.relative_to(REPO)).replace("\\","/")}}
(OUT/"C2_PREDICTIVE_V2_1432575_FINAL_HARVEST_IMAGES_MANIFEST_20261231.json").write_text(json.dumps(man,indent=2)+"\n",encoding="utf-8"); print("MANIFEST",len(imgs))
