import csv,gzip,json,math,textwrap
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=ROOT/"results/validation/adaptive_increment_controller_v1"
CASES=[
 {"key":"case2","tag":"c2_reduced_1432481_rfu_overlay_20261230","prefix":"C2_REDUCED_1432481","job_id":"1432481","curve_title":"Reduced Case 2 1432481 (R=6*l0 donor, reduced adaptive refinement, 6 accepted cycles)","fixed_title":"Highly Refined Fixed Case 2 (1431472)","fixed_csv":BASE/"c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv","hist":BASE/"live_verify_3jobs_1800_20261230/full_history.json","ev":BASE/"c2_reduced_1432481_rfu_overlay_20261230/evidence","cost":BASE/"c2_reduced_1432481_rfu_overlay_20261230/evidence/cycle_cost_breakdown.json","final_elems":11575,"fixed_elems":50024,"fixed_cost_sec":204263.0,"retained_peak_kN":0.52066708,"fixed_cost_note":"fixed PBS walltime 56:44:23 = 204,263 s"},
 {"key":"case3","tag":"c3_lpc_1432179_rfu_overlay_20261230","prefix":"C3_CURRENT_1432179","job_id":"1432179","curve_title":"Current Case 3 1432179 (LPC_C26_R6, 30 accepted cycles)","fixed_title":"Highly Refined Fixed Case 3 (1431457, 152,876 elements)","fixed_csv":BASE/"c3_final_harvest_20261226/C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv","hist":BASE/"live_verify_3jobs_1810_20261230/full_history.json","ev":BASE/"c3_lpc_1432179_rfu_overlay_20261230/evidence","cost":BASE/"c3_lpc_1432179_rfu_overlay_20261230/evidence/cycle_cost_breakdown.json","final_elems":76306,"fixed_elems":152876,"fixed_cost_sec":165374.0,"retained_peak_kN":4.7555836,"fixed_cost_note":"fixed PBS walltime 45:56:14 = 165,374 s; fixed curve/elements verified from C3_FIXED_1431457_FINAL_HARVEST"}]
def load_fixed(p):
 rows=list(csv.DictReader(Path(p).open(encoding="utf-8"))); uk=next(k for k in ("u2_mm","u2_end_mm") if k in rows[0]); fk=next(k for k in ("rf2_kN","rf2_kn","rf2_end_kN") if k in rows[0]); return [(float(r[uk]),float(r[fk])) for r in rows]
def assemble(c):
 ev=Path(c["ev"]); hist=json.loads(Path(c["hist"]).read_text())["rows"]; donor=next((r for r in hist if r.get("kind")=="COARSE_DONOR"),{}); cutoff=int(donor.get("cutoff_inc") or 0); acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; acc.sort(key=lambda r:int(r.get("cycle") or 0))
 dr=json.load(gzip.open(ev/"donor/odb_extract.json.gz","rt",encoding="utf-8")); pts=[]; meta=[]
 for fr in dr.get("steps",[])[0].get("frames",[]):
  inc=int(fr.get("increment",0))
  if inc>cutoff: continue
  u=float(fr["rp_u"]["999999"][1]); rf=0.0 if inc==0 else float(fr["rp_rf"]["999999"][1]); pts.append((u,rf)); meta.append({"series":"current","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":u,"rf2_kN":rf})
 for r in acc:
  aid=r["attempt_id"]; p=ev/"attempts"/aid/"rf_u_increments.csv"
  for rr in csv.DictReader(p.open(encoding="utf-8")):
   u=float(rr["u2_mm"]); rf=float(rr["rf2_kN"]); pts.append((u,rf)); meta.append({"series":"current","cycle":int(r["cycle"]),"attempt_id":aid,"step":int(rr["step"]),"increment":int(rr["increment"]),"u2_mm":u,"rf2_kN":rf})
 return pts,meta,acc,len(acc)
def leaves(cnt): return 0
for c in CASES:
 out=BASE/c["tag"]; out.mkdir(parents=True,exist_ok=True); cur,curmeta,acc,nacc=assemble(c); fixed=load_fixed(c["fixed_csv"])
 cpidx=max(range(len(cur)),key=lambda i:cur[i][1]); cpeak=cur[cpidx]; cpeak_meta=curmeta[cpidx]; cterm=cur[-1]; fpidx=max(range(len(fixed)),key=lambda i:fixed[i][1]); fpeak=fixed[fpidx]; fterm=fixed[-1]
 cost=json.loads(Path(c["cost"]).read_text())["totals"]; total_sec=float(cost.get("total_cycle_sec") or 0); rej_sec=float(cost.get("total_rejected_cycle_sec") or 0); rej_pct=100.0*rej_sec/total_sec if total_sec else 0.0
 peak_diff_pct=100.0*(cpeak[1]-fpeak[1])/fpeak[1]; term_pct=100.0*cterm[1]/cpeak[1]; fterm_pct=100.0*fterm[1]/fpeak[1]; retained_peak=float(c["retained_peak_kN"]); retained_diff_pct=100.0*(retained_peak-fpeak[1])/fpeak[1]; retained_term_pct=100.0*cterm[1]/retained_peak
 # combined raw CSV
 csvp=out/f"{c['prefix']}_RF_u_VS_FIXED_FROM_ZERO_20261230.csv"
 with csvp.open("w",newline="",encoding="utf-8") as fh:
  w=csv.writer(fh); w.writerow(["series","cycle","attempt_id","step","increment","u2_mm","rf2_kN","point_index"])
  for i,m in enumerate(curmeta): w.writerow([m["series"],m["cycle"],m["attempt_id"],m["step"],m["increment"],f"{m['u2_mm']:.12g}",f"{m['rf2_kN']:.12g}",i])
  for i,(u,rf) in enumerate(fixed): w.writerow(["fixed", "", "", "", "", f"{u:.12g}", f"{rf:.12g}", i])
 # figure
 fig=Figure(figsize=(17.2,10.8),dpi=140,facecolor="white"); canvas=FigureCanvasAgg(fig)
 fig.text(0.5,0.972,f"{c['key'].upper()} RF2 vs u2 — {'Reduced Case 2 1432481' if c['key']=='case2' else 'Current Case 3 1432179'} vs {'Highly Refined Fixed Case 2 (1431472)' if c['key']=='case2' else 'Highly Refined Fixed Case 3 (1431457)'}",ha="center",va="center",fontsize=14.6,fontweight="bold")
 fig.text(0.5,0.947,"Complete raw solver increment traces from (0,0), unsmoothed; real snap/staircase drops preserved; markers = complete-solver peak and terminal",ha="center",va="center",fontsize=10.0,color="#333333")
 ax=fig.add_axes([0.06,0.105,0.585,0.785]);
 ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.45,label=f"{c['fixed_title']} — raw solver increments ({len(fixed):,} pts)",zorder=2)
 ax.plot([p[0] for p in cur],[p[1] for p in cur],color="#d62728",lw=1.75,label=f"{c['curve_title']} — raw solver increments ({len(cur):,} pts)",zorder=3)
 # markers
 ax.scatter([fpeak[0]],[fpeak[1]],marker="o",s=80,facecolor="#111111",edgecolor="white",linewidth=0.8,zorder=6)
 ax.scatter([cterm[0]],[cterm[1]],marker="X",s=100,color="#111111",zorder=6)
 ax.scatter([cpeak[0]],[cpeak[1]],marker="o",s=85,facecolor="#d62728",edgecolor="white",linewidth=0.8,zorder=7)
 ax.scatter([cterm[0]],[cterm[1]],marker="X",s=105,color="#d62728",zorder=7)
 if c["key"]=="case2":
  ax.annotate(f"Cur peak c{cpeak_meta['cycle']} s{cpeak_meta['step']} i{cpeak_meta['increment']}\n{cpeak[1]:.8g} kN",xy=cpeak,xytext=(-30,-34),ha="right",textcoords="offset points",fontsize=8.0,color="#b30000",arrowprops=dict(arrowstyle="->",color="#b30000",lw=0.9))
  ax.annotate(f"Fixed peak\n{fpeak[1]:.8g} kN",xy=fpeak,xytext=(18,-58),ha="left",textcoords="offset points",fontsize=8.0,color="#111111",arrowprops=dict(arrowstyle="->",color="#111111",lw=0.9))
 else:
  ax.annotate(f"Cur peak c{cpeak_meta['cycle']} s{cpeak_meta['step']} i{cpeak_meta['increment']}\n{cpeak[1]:.8g} kN",xy=cpeak,xytext=(-18,28),ha="left",textcoords="offset points",fontsize=8.3,color="#b30000",arrowprops=dict(arrowstyle="->",color="#b30000",lw=0.9))
  ax.annotate(f"Fixed peak\n{fpeak[1]:.8g} kN",xy=fpeak,xytext=(14,-30),ha="left",textcoords="offset points",fontsize=8.3,color="#111111",arrowprops=dict(arrowstyle="->",color="#111111",lw=0.9))
 ax.annotate(f"Current terminal\n{cterm[1]:.8g} kN",xy=cterm,xytext=(-8,22),ha="right",textcoords="offset points",fontsize=8.0,color="#b30000",arrowprops=dict(arrowstyle="->",color="#b30000",lw=0.9))
 ax.annotate(f"Fixed terminal\n{fterm[1]:.8g} kN",xy=fterm,xytext=(-10,34),ha="right",textcoords="offset points",fontsize=8.0,color="#111111",arrowprops=dict(arrowstyle="->",color="#111111",lw=0.9))
 xmax=max(max(p[0] for p in cur),max(p[0] for p in fixed))*1.06; ymax=max(max(p[1] for p in cur),max(p[1] for p in fixed))*1.14
 ax.set_xlim(0,xmax); ax.set_ylim(0,ymax); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.85); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9.5); ax.legend(loc="upper right",fontsize=8.8,framealpha=0.94)
 # side info
 info=fig.add_axes([0.665,0.055,0.325,0.845]); info.axis("off"); info.set_xlim(0,1); info.set_ylim(0,1); info.add_patch(matplotlib.patches.Rectangle((0,0),1,1,facecolor="#f7f7f7",edgecolor="#888888",lw=1.1,zorder=0))
 lines=[
  ("METRICS / ANNOTATIONS", 11.2, "bold", "#111111"),
  (f"Current: {'reduced/adaptive job 1432481' if c['key']=='case2' else 'LPC adaptive continuation job 1432179'}",9.4,"bold","#b30000"),
  (f"• Complete peak {cpeak[1]:.8g} kN @ c{cpeak_meta['cycle']} s{cpeak_meta['step']} i{cpeak_meta['increment']}, u2 {cpeak[0]:.8g} mm",8.9,"normal","#b30000"),
  (f"• Recorded endpoint/retained peak {retained_peak:.8g} kN ({retained_diff_pct:+.4f}% vs fixed)",8.7,"normal","#b30000"),
  (f"• Terminal u2 {cterm[0]:.8g} mm, RF2 {cterm[1]:.8g} kN = {term_pct:.4f}% complete peak ({retained_term_pct:.4f}% retained)",8.7,"normal","#b30000"),
  (f"• Final elements {c['final_elems']:,} (accepted terminal cycle)",8.9,"normal","#b30000"),
  (f"• Total cost incl. rejected {total_sec:,.3f} s; rejected {rej_sec:,.3f} s ({rej_pct:.2f}%)",8.7,"normal","#b30000"),
  (f"• Accepted cycles {nacc}; raw solver points {len(cur):,}",8.7,"normal","#b30000"),
  ("",4,"normal","#111111"),
  (f"Fixed reference: {'Fixed Case 2 (1431472)' if c['key']=='case2' else 'Fixed Case 3 (1431457)'}; {len(fixed):,} raw pts",9.0,"bold","#111111"),
  (f"• Peak u2 {fpeak[0]:.8g} mm, RF2 {fpeak[1]:.8g} kN",8.8,"normal","#111111"),
  (f"• Terminal u2 {fterm[0]:.8g} mm, RF2 {fterm[1]:.8g} kN = {fterm_pct:.4f}% fixed peak",8.7,"normal","#111111"),
  (f"• Final elements: {f'{c['fixed_elems']:,}' if c['fixed_elems'] else 'not recorded in local curve metadata'}",8.6,"normal","#111111"),
  (f"• Cost: {f'{c['fixed_cost_sec']:,.0f} s (fixed PBS walltime)' if c['fixed_cost_sec'] else 'not recorded in local fixed metadata'}",8.6,"normal","#111111"),
  ("",4,"normal","#111111"),
  ("PEAK DIFFERENCE (complete-solver peaks)",9.8,"bold","#111111"),
  (f"Current − fixed = {cpeak[1]-fpeak[1]:+.8g} kN = {peak_diff_pct:+.4f}%",9.4,"bold","#111111"),
  ("",4,"normal","#111111"),
  ("MARKERS: ● solver peak   ✖ terminal point",8.8,"bold","#111111"),
  ("Raw data only; no smoothing; snap/staircase drops preserved. Rejected attempts excluded from physical trajectory; rejected cost included above.",8.3,"normal","#333333"),
 ]
 y=0.955
 for txt,fs,fw,col in lines:
  if txt:
   for sub in (textwrap.wrap(txt,width=66) or [""]):
    info.text(0.03,y,sub,ha="left",va="top",fontsize=fs,fontweight=fw,color=col)
    y-=(fs+1.3)/390.0
  else:
   y-=0.018
 outp=out/f"{c['prefix']}_RF_u_VS_FIXED_OVERLAY_20261230.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
 metrics={"schema":f"{c['prefix']}_RF_u_VS_FIXED_OVERLAY_V1","date":"2026-12-30","case_id":c["key"],"job_id":c["job_id"],"current":{"title":c["curve_title"],"points":len(cur),"accepted_cycles":nacc,"complete_solver_peak":{"u2_mm":cpeak[0],"rf2_kN":cpeak[1],"cycle":cpeak_meta["cycle"],"attempt_id":cpeak_meta["attempt_id"],"step":cpeak_meta["step"],"increment":cpeak_meta["increment"]},"recorded_endpoint_peak_kN":retained_peak,"terminal":{"u2_mm":cterm[0],"rf2_kN":cterm[1],"pct_of_complete_peak":term_pct,"pct_of_retained_peak":retained_term_pct},"final_elements":c["final_elems"],"total_cost_including_rejected_sec":total_sec,"rejected_cost_sec":rej_sec,"rejected_cost_pct":rej_pct,"cost_breakdown":cost},"fixed":{"title":c["fixed_title"],"curve_csv":str(Path(c["fixed_csv"]).relative_to(ROOT)).replace("\\","/"),"points":len(fixed),"peak":{"u2_mm":fpeak[0],"rf2_kN":fpeak[1]},"terminal":{"u2_mm":fterm[0],"rf2_kN":fterm[1],"pct_of_peak":fterm_pct},"final_elements":c["fixed_elems"],"cost_sec":c["fixed_cost_sec"],"cost_note":c["fixed_cost_note"]},"peak_difference":{"complete_solver_absolute_kN":cpeak[1]-fpeak[1],"complete_solver_percent_vs_fixed":peak_diff_pct,"recorded_endpoint_absolute_kN":retained_peak-fpeak[1],"recorded_endpoint_percent_vs_fixed":retained_diff_pct},"combined_raw_csv":str(csvp.relative_to(ROOT)).replace("\\","/"),"image":str(outp.relative_to(ROOT)).replace("\\","/"),"raw_unsmoothed":True,"snap_staircase_preserved":True,"rejected_attempts_in_curve":False,"rejected_cost_included":True,"model_used":"Command Code coordinator for read-only remote per-increment fetch, trajectory assembly, plotting/annotations; free model stealth/glyph-cluster:free for guarded-SSH live/final status verification"}
 (out/f"{c['prefix']}_RF_u_VS_FIXED_METRICS_20261230.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
 print("DONE",c["key"],"cur_pts",len(cur),"fixed_pts",len(fixed),"cur_peak",cpeak,"term",cterm,"term_pct",round(term_pct,4),"fixed_peak",fpeak,"peak_diff_pct",round(peak_diff_pct,4),"cost",round(total_sec,3),"rej",round(rej_sec,3))
