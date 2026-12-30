import csv,gzip,json,math
from pathlib import Path
import numpy as np,matplotlib
matplotlib.use("Agg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.collections import LineCollection,PolyCollection
from matplotlib.colors import Normalize
from PIL import Image
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=ROOT/"results/validation/adaptive_increment_controller_v1"
JOBS=[
 {"id":"1431993","tag":"c3_lpep_1431993_harvest_20261230","prefix":"C3_LPEP_1431993","case":"case3","title":"Current Case3 LPEP 1431993 — stopped LP cap4","pbs":{"job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LPEP_C26_R5","state":"F","exit_status":0,"queue":"longq","walltime":"04:04:34","walltime_sec":14674,"cput":"04:02:00","cput_sec":14520,"mem_kb":28467376,"exec_host":"mnode007/0","stime":"Tue Dec 29 18:48:49 2026","obittime":"Tue Dec 29 22:53:32 2026"},"fixed":BASE/"c3_final_harvest_20261226/C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv","thesis":BASE/"C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv"},
 {"id":"1431994","tag":"c3_lp_1431994_harvest_20261230","prefix":"C3_LP_1431994","case":"case3","title":"Fresh Case3 LP 1431994 — stopped LP cap4","pbs":{"job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V2D030_LP_C4_R5","state":"F","exit_status":0,"queue":"longq","walltime":"04:19:41","walltime_sec":15581,"cput":"04:17:01","cput_sec":15421,"mem_kb":29531264,"exec_host":"mnode004/1","stime":"Tue Dec 29 18:15:46 2026","obittime":"Tue Dec 29 22:35:34 2026"},"fixed":BASE/"c3_final_harvest_20261226/C3_FIXED_1431457_FINAL_RF_u_FROM_ZERO_20261226.csv","thesis":BASE/"C3_V21DISC4L0_R5_RF_u_from_zero_20261224.csv"},
 {"id":"1431995","tag":"c2_lp_1431995_harvest_20261230","prefix":"C2_LP_1431995","case":"case2","title":"Current Case2 LP 1431995 — stopped LP cap4","pbs":{"job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C6_R11","state":"F","exit_status":0,"queue":"longq","walltime":"05:13:45","walltime_sec":18825,"cput":"05:07:03","cput_sec":18423,"mem_kb":30582540,"exec_host":"mnode005/0","stime":"Tue Dec 29 18:18:26 2026","obittime":"Tue Dec 29 23:32:19 2026"},"fixed":BASE/"c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv","thesis":BASE/"C2_FRESH_V21DISC4L0_RFu_cycles1_23_20261223.csv"},
 {"id":"1431996","tag":"c2_lp_1431996_harvest_20261230","prefix":"C2_LP_1431996","case":"case2","title":"Fresh Case2 LP 1431996 — COMPLETED_SEVERANCE","pbs":{"job_name":"PK_AUTODRV_C2_SINGLEJOB_EQ_V2D030_LP_C7_R4","state":"F","exit_status":0,"queue":"longq","walltime":"01:55:48","walltime_sec":6948,"cput":"01:52:56","cput_sec":6776,"mem_kb":20045684,"exec_host":"mnode004/1","stime":"Tue Dec 29 22:35:36 2026","obittime":"Wed Dec 30 00:31:32 2026"},"fixed":BASE/"c2_r3_1431591_harvest_20261227/evidence/clean_fixed_1431472_rf_u.csv","thesis":BASE/"C2_FRESH_V21DISC4L0_RFu_cycles1_23_20261223.csv"},
]
def sm(rows,k): return round(sum(float(r.get(k) or 0) for r in rows),3)
def load_csv_curve(p,uk="u2_mm",fk="rf2_kN"):
    out=[]; rows=list(csv.DictReader(Path(p).open(encoding="utf-8")))
    for r in rows:
        up=next((k for k in (uk,"u2_mm","u2_end_mm") if k in r),None); fp=next((k for k in (fk,"rf2_kN","rf2_end_kN","rf2_kn") if k in r),None)
        try:
            if up and fp: out.append((float(r[up]),float(r[fp])))
        except Exception: pass
    return out
def snap_metrics(snap,cfg):
    nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; de={int(x[0]):float(x[1]) for x in snap["d_elem"]}
    conn={int(q[0]):[int(x) for x in q[1:]] for q in snap["quads"]}; conn.update({int(t[0]):[int(x) for x in t[1:]] for t in snap["tris"]})
    good={e for e,v in de.items() if v>=.5}; hi={n:d for n,d in dn.items() if d>=.5}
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
    comps.sort(key=len,reverse=True)
    cm=[{"size":len(c),"x_min":round(min(nodes[i][0] for i in c),6),"x_max":round(max(nodes[i][0] for i in c),6),"y_min":round(min(nodes[i][1] for i in c),6),"y_max":round(max(nodes[i][1] for i in c),6),"peak_d":round(max(dn[i] for i in c),4)} for c in comps[:6]]
    pb=cfg["geometry"].get("plate_bounds",[0,1,0,1]); right=float(pb[1]); tol=max(1e-6,0.002*(right-float(pb[0])))
    ex=[(nodes[n][0],nodes[n][1],dn[n]) for n in hi if nodes[n][0]>=right-tol]
    tip=max([(nodes[n][0],nodes[n][1],dn[n]) for n in hi],key=lambda x:x[0]) if hi else None
    return {"n_nodes":len(nodes),"n_elems":len(conn),"n_q4":len(snap["quads"]),"n_t3":len(snap["tris"]),"d_ge_0p5_elems":len(good),"components_d_ge_0p5":len(comps),"largest_components":cm,"tip_max_x_d_ge_0p5_node":[round(tip[0],6),round(tip[1],6),round(tip[2],4)] if tip else None,"secondary_component_count":max(0,len(comps)-1),"right_edge_exit_nodes_d_ge_0p5":len(ex),"right_edge_exit_y_min_mm":round(min(x[1] for x in ex),4) if ex else None,"right_edge_exit_y_max_mm":round(max(x[1] for x in ex),4) if ex else None,"right_edge_exit_max_d":round(max(x[2] for x in ex),4) if ex else None}
def render_pair(snap,cfg,outdir,prefix,title,sub):
    pb=cfg["geometry"].get("plate_bounds",[0,1,0,1]); x0,x1,y0,y1=map(float,pb)
    nodes={int(n[0]):(float(n[1]),float(n[2])) for n in snap["nodes"]}; dn={int(x[0]):float(x[1]) for x in snap["d_node"]}; polys=[]; dvals=[]; edges=set()
    for q in snap["quads"]:
        ids=[int(x) for x in q[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
        for k in range(4): a,b=ids[k],ids[(k+1)%4]; edges.add((a,b) if a<b else (b,a))
    for t in snap["tris"]:
        ids=[int(x) for x in t[1:]]; polys.append([nodes[i] for i in ids]); dvals.append(sum(dn.get(i,0.0) for i in ids)/len(ids))
        for k in range(3): a,b=ids[k],ids[(k+1)%3]; edges.add((a,b) if a<b else (b,a))
    dvals=np.asarray(dvals,float); outs={}
    for kind in ("mesh_only","damage_only"):
        fig=Figure(figsize=(15.5,10.2),dpi=115,facecolor="white"); canvas=FigureCanvasAgg(fig)
        fig.text(0.5,0.955,title,ha="center",va="center",fontsize=17,fontweight="bold")
        fig.text(0.5,0.918,sub,ha="center",va="center",fontsize=10.5,color="#333333")
        ax=fig.add_axes([0.23,0.09,0.54,0.72]); ax.set_xlim(x0,x1); ax.set_ylim(y0,y1); ax.set_aspect("equal",adjustable="box"); ax.set_xlabel("x (mm)",fontsize=12); ax.set_ylabel("y (mm)",fontsize=12); ax.tick_params(labelsize=10)
        if kind=="mesh_only":
            ax.add_collection(LineCollection([[nodes[a],nodes[b]] for a,b in edges],colors="#2b2b2b",linewidths=0.06,antialiased=False)); ax.set_title("Mesh only",fontsize=15,pad=8); outp=outdir/f"{prefix}_{kind}.png"
        else:
            pc=PolyCollection(polys,array=dvals,cmap="inferno",norm=Normalize(0,1),edgecolors="none",linewidths=0,antialiased=False); ax.add_collection(pc); ax.set_title("Phase-field damage only",fontsize=15,pad=8); cax=fig.add_axes([0.80,0.09,0.015,0.72]); cb=fig.colorbar(pc,cax=cax); cb.set_ticks([0,0.2,0.4,0.6,0.8,1.0]); cb.ax.tick_params(labelsize=10); cb.set_label("Phase-field damage d (inferno 0-1)",fontsize=12); outp=outdir/f"{prefix}_{kind}.png"
        canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp); outs[kind]=outp
    return outs
def render_overlay(job,curve,outdir,prefix,final_pt,job_peak,term_text):
    fixed=load_csv_curve(job["fixed"]); thesis=load_csv_curve(job["thesis"])
    fpk=max(fixed,key=lambda p:p[1]) if fixed else (0,0); tpk=max(thesis,key=lambda p:p[1]) if thesis else (0,0)
    xmax=max([p[0] for p in curve]+[1e-6])*1.1
    fig=Figure(figsize=(15.5,8.8),dpi=135,facecolor="white"); canvas=FigureCanvasAgg(fig); ax=fig.add_axes([0.08,0.13,0.86,0.72])
    if fixed: ax.plot([p[0] for p in fixed],[p[1] for p in fixed],color="#111111",lw=1.6,label=f"Fixed reference (peak {fpk[1]:.6f} kN)")
    if thesis: ax.plot([p[0] for p in thesis],[p[1] for p in thesis],color="#1f77b4",lw=1.5,label=f"Previous thesis result (peak {tpk[1]:.6f} kN)")
    ax.plot([p[0] for p in curve],[p[1] for p in curve],color="#d62728",lw=1.9,label=f"{job['prefix']} LP (solver peak {job_peak:.8f} kN, final {final_pt[1]:.8f} kN)")
    ax.set_xlim(0,max(xmax, max([p[0] for p in fixed]+[p[0] for p in thesis]+[0])*1.05)); ax.set_ylim(0,max([p[1] for p in curve]+[p[1] for p in fixed]+[p[1] for p in thesis]+[0.001])*1.12); ax.grid(True,color="#d0d0d0",ls=":",lw=0.65,alpha=0.8); ax.set_xlabel("Prescribed displacement u2 (mm)",fontsize=11); ax.set_ylabel("Reaction force RF2 (kN)",fontsize=11); ax.tick_params(labelsize=9); ax.legend(loc="upper right",fontsize=8.5); ax.set_title(f"{job['title']} RF-u overlay from (0,0) vs fixed and previous thesis | {term_text}",fontsize=12,fontweight="bold")
    outp=outdir/f"{prefix}_RF_u_OVERLAY_20261230.png"; canvas.draw(); Image.fromarray(np.asarray(canvas.buffer_rgba())[:,:,:3]).save(outp)
    return outp,{"fixed_peak_kN":fpk[1],"thesis_peak_kN":tpk[1],"fixed_points":len(fixed),"thesis_points":len(thesis)}
summary={"schema":"ALL_FOUR_LP_HARVEST_SUMMARY_V1","date":"2026-12-30","model_used":{"coordinator":"Command Code coordinator for fetch/harvest/images/analysis/PAD","free_model":["stealth/glyph-cluster:free used guarded-SSH qstat/final-state/run-dir inspection"]},"jobs":[]}
for job in JOBS:
    out=BASE/job["tag"]; ev=out/"evidence"; cp=json.loads((ev/"checkpoint.json").read_text()); rs=json.loads((ev/"run_summary.json").read_text()); hist=json.loads((ev/"full_history.json").read_text())["rows"]; cfg=json.loads((ev/"config_snapshot.json").read_text())["config"]
    acc=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; rej=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]; final=acc[-1]; donor=cp["donor"]
    lastcyc=max(int(r.get("cycle") or 0) for r in rej+acc); rejlast=[r for r in rej if int(r.get("cycle") or 0)==lastcyc]; lastrej=rej[-1]
    # RF-u from zero
    dr=json.load(gzip.open(ev/"donor/coarse_donor/odb_extract.json.gz","rt",encoding="utf-8")); coarse=next((r for r in hist if r.get("kind")=="COARSE_DONOR"),{}); cutoff=int(coarse.get("cutoff_inc") or 0)
    rfu=[]
    for fr in dr.get("steps",[{}])[0].get("frames",[]):
        inc=int(fr.get("increment",0))
        if inc>cutoff: continue
        rfu.append({"source":"DONOR_STEP1","cycle":0,"attempt_id":"coarse_donor","step":1,"increment":inc,"u2_mm":float(fr["rp_u"]["999999"][1]),"rf2_kN":0.0 if inc==0 else float(fr["rp_rf"]["999999"][1])})
    for r in acc:
        p=ev/"attempts"/r["attempt_id"]/"rf_u_increments.csv"
        if p.is_file():
            for x in sorted(csv.DictReader(p.open(encoding="utf-8")),key=lambda z:(int(z["step"]),int(z["increment"]))): rfu.append({"source":"ACCEPTED_CYCLE_INCREMENT","cycle":int(r["cycle"]),"attempt_id":r["attempt_id"],"step":int(x["step"]),"increment":int(x["increment"]),"u2_mm":float(x["u2_mm"]),"rf2_kN":float(x["rf2_kN"])})
    csvp=out/f"{job['prefix']}_RF_u_FROM_ZERO_20261230.csv"
    with csvp.open("w",newline="",encoding="utf-8") as fh:
        w=csv.writer(fh); w.writerow(["source","cycle","attempt_id","step","increment","u2_mm","rf2_kN"])
        for r in rfu: w.writerow([r["source"],r["cycle"],r["attempt_id"],r["step"],r["increment"],f"{r['u2_mm']:.12g}",f"{r['rf2_kN']:.12g}"])
    curve=[(r["u2_mm"],r["rf2_kN"]) for r in rfu]; peak=max(curve,key=lambda p:p[1]) if curve else (0,0); final_pt=(float(donor["u2_mm"]),float(donor["rf2_kN"])); retained=float(cp.get("peak_rf2_kN") or peak[1]); pct=100*final_pt[1]/retained; threshold=.05*retained
    severed=bool(str(cp.get("status")).startswith("COMPLETED_SEVERANCE") or rs.get("severance_achieved") or final_pt[1]<=threshold)
    sacc=json.loads((ev/"attempts"/final["attempt_id"]/"mesh_damage_snapshot.json").read_text()); srej=json.loads((ev/"attempts"/lastrej["attempt_id"]/"mesh_damage_snapshot.json").read_text())
    ma=snap_metrics(sacc,cfg); mr=snap_metrics(srej,cfg)
    # images
    subacc=f"u2 {final_pt[0]:.10g} mm · RF2 {final_pt[1]:.8g} kN = {pct:.4f}% peak {retained:.8g} kN · {'SEVERED' if severed else 'unsevered'} · {ma['n_elems']} elems"
    subrej=f"rejected terminal cycle {lastcyc} {lastrej['attempt_id']} · {mr['n_elems']} elems · reasons {str(lastrej.get('rejection_reasons') or '')[:150]}"
    ia=render_pair(sacc,cfg,out,f"{job['prefix']}_accepted_c{int(final['cycle'])}",f"{job['title']} — final accepted cycle {int(final['cycle'])}",subacc)
    ir=render_pair(srej,cfg,out,f"{job['prefix']}_rejected_c{lastcyc}_{lastrej['attempt_id'].split('_att')[-1].split('_h')[0]}",f"{job['title']} — latest rejected cycle {lastcyc}",subrej)
    # composite from rendered images
    imgs=[Image.open(ia["mesh_only"]).convert("RGB"),Image.open(ia["damage_only"]).convert("RGB"),Image.open(ir["mesh_only"]).convert("RGB"),Image.open(ir["damage_only"]).convert("RGB")]
    w,h=imgs[0].size; comp=Image.new("RGB",(2*w,2*h),"white"); [comp.paste(imgs[i],((i%2)*w,(i//2)*h)) for i in range(4)]; compos=out/f"{job['prefix']}_ACCEPTED_REJECTED_COMPOSITE_2x2.png"; comp.save(compos)
    ov,refpeaks=render_overlay(job,curve,out,job["prefix"],final_pt,peak[1],("SEVERED" if severed else "stopped "+str(cp.get("termination_reason"))))
    cc=list(csv.DictReader((ev/"cycle_cost_breakdown.csv").open(encoding="utf-8"))); ar=[r for r in cc if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")=="true"]; rr=[r for r in cc if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")!="true"]
    lp_events=[]; stop_lp=None
    for ln in (ev/"driver.log.jsonl").open(encoding="utf-8"):
        try:o=json.loads(ln)
        except:continue
        if o.get("event")=="coverage_guard_local_patch_retry": lp_events.append(o)
        if o.get("event") in ("stop_coverage_guard_local_patch_limit","driver_stop"): stop_lp=o
    lp_levels=[int(r.get("coverage_local_patch_level") or 0) for r in rej]
    last_lp=(lp_events[-1].get("local_patch") or {}) if lp_events else {}
    status_counts={s:sum(1 for r in rej if r.get("status")==s) for s in sorted(set(r.get("status") for r in rej))}
    policy_counts={s:sum(1 for r in rej if str(r.get("coverage_rollback_policy") or "n/a")==s) for s in sorted(set(str(r.get("coverage_rollback_policy") or "n/a") for r in rej))}
    healing_rows=sum(1 for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and (int(r.get("d_healing_count") or 0)>0 or int(r.get("h_healing_count") or 0)>0))
    snaps_rows=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and r.get("snap_exception_applied")]
    # complete fracture verification for severed
    fracture=None
    if severed:
        # check component reaching right boundary and d>=0.95 path extent
        right_comp=None
        byte=ma["largest_components"]
        for c in byte:
            if ma["right_edge_exit_nodes_d_ge_0p5"]>0 and c["x_max"]>=max(ma["largest_components"],key=lambda z:z["x_max"])["x_max"]-1e-6 and c["size"]>=2: right_comp=c; break
        fracture={"rf2_below_severance_threshold":final_pt[1]<=threshold,"rf2_pct_of_peak":pct,"right_edge_exit_nodes_d_ge_0p5":ma["right_edge_exit_nodes_d_ge_0p5"],"right_edge_exit_y_range_mm":[ma["right_edge_exit_y_min_mm"],ma["right_edge_exit_y_max_mm"]],"right_reaching_component":right_comp,"complete_fracture_verified":bool(final_pt[1]<=threshold and ma["right_edge_exit_nodes_d_ge_0p5"]>0 and right_comp is not None)}
    metrics={"schema":f"{job['prefix']}_HARVEST_V1","date":"2026-12-30","job_id":job["id"],"case_id":job["case"],"pbs":job["pbs"],"status":cp.get("status"),"phase":cp.get("phase"),"termination_reason":cp.get("termination_reason"),"severed":severed,"last_accepted_cycle":int(final["cycle"]),"last_accepted_attempt":final["attempt_id"],"final_accepted":{"u2_mm":final_pt[0],"rf2_kN":final_pt[1],"pct_of_retained_peak":pct,"retained_peak_kN":retained,"solver_peak_rf2_kN":peak[1],"solver_peak_u2_mm":peak[0],"severance_threshold_kN":threshold},"peak_comparison_vs_refs":refpeaks,"crack_state_accepted":ma,"crack_state_latest_rejected":mr,"latest_rejected":{"cycle":lastcyc,"attempt_id":lastrej["attempt_id"],"status":lastrej.get("status"),"reasons":lastrej.get("rejection_reasons"),"coverage_guard":lastrej.get("coverage_guard")},"complete_fracture_verification":fracture,"snaps":{"snap_exception_rows":len(snaps_rows),"snap_exception_attempts":[r.get("attempt_id") for r in snaps_rows],"no_physical_snap_stop":cp.get("status")!="STOPPED_PHYSICAL_SNAP_EVENT"},"healing":{"attempts_with_healing":healing_rows,"last_attempt_d_healing":lastrej.get("d_healing_count"),"last_attempt_h_healing":lastrej.get("h_healing_count")},"guard":{"attempts_total_rows":len([r for r in hist if r.get("kind")=="CYCLE_ATTEMPT"]),"accepted_attempts":len(acc),"rejected_attempts":len(rej),"status_counts":status_counts,"policy_counts":policy_counts,"local_patch_retry_events":len(lp_events),"local_patch_levels":lp_levels,"last_local_patch_centers_count":len(last_lp.get("centers_mm") or []),"last_local_patch_sources":last_lp.get("sources"),"max_local_patch_level":max(lp_levels or [0]),"max_halving_level":max([int(r.get("halving_level") or 0) for r in rej] or [0]),"max_coverage_enlarge_level":max([int(r.get("coverage_enlarge_level") or 0) for r in rej] or [0]),"terminal_cycle_rejected":len(rejlast),"terminal_cycle_reasons":{"outside_nodes_max":max([int((r.get("coverage_guard") or {}).get("damage_outside_refined_new_nodes") or 0) for r in rejlast] or [0]),"coarse_ahead_max":max([int((r.get("coverage_guard") or {}).get("tip_ahead_4l0_coarse_elems") or 0) for r in rejlast] or [0]),"secondary_outside_count":max([int((r.get("coverage_guard") or {}).get("secondary_hotspot_outside_refined_count") or 0) for r in rejlast] or [0])},"stop_event":stop_lp},"elements":{"accepted_final":ma["n_elems"],"accepted_q4":ma["n_q4"],"accepted_t3":ma["n_t3"],"accepted_nodes":ma["n_nodes"],"latest_rejected":mr["n_elems"],"max_rejected":max([int(r.get("elems") or 0) for r in rej] or [0])},"cost":{"driver_cumulative_solver_wall_sec":cp.get("cumulative_solver_wall_sec"),"pbs_walltime_sec":job["pbs"]["walltime_sec"],"pbs_cput_sec":job["pbs"]["cput_sec"],"accepted_attempts":len(ar),"rejected_attempts":len(rr),"accepted_total_cycle_sec":sm(ar,"total_cycle_sec"),"rejected_total_cycle_sec":sm(rr,"total_cycle_sec"),"accepted_solver_sec":sm(ar,"abaqus_solve_sec"),"rejected_solver_sec":sm(rr,"abaqus_solve_sec"),"rejected_preprocessing_sec":sm(rr,"preprocessing_sec"),"total_attempt_cost_sec":sm(cc,"total_cycle_sec"),"cost_including_rejected":"included above"},"images":{"accepted_mesh_only":str(ia["mesh_only"].relative_to(BASE)).replace("\\","/"),"accepted_damage_only":str(ia["damage_only"].relative_to(BASE)).replace("\\","/"),"rejected_mesh_only":str(ir["mesh_only"].relative_to(BASE)).replace("\\","/"),"rejected_damage_only":str(ir["damage_only"].relative_to(BASE)).replace("\\","/"),"composite_2x2":str(compos.relative_to(BASE)).replace("\\","/"),"rf_u_overlay":str(ov.relative_to(BASE)).replace("\\","/" ),"rf_u_csv":str(csvp.relative_to(BASE)).replace("\\","/")},"model_used":{"coordinator":"Command Code coordinator for fetch/harvest/images/analysis/PAD","free_model":["stealth/glyph-cluster:free used guarded-SSH qstat/final-state/run-dir inspection"]}}
    (out/f"{job['prefix']}_HARVEST_20261230.json").write_text(json.dumps(metrics,indent=2)+"\n",encoding="utf-8")
    summary["jobs"].append({"job_id":job["id"],"tag":job["tag"],"harvest_json":str((out/f"{job['prefix']}_HARVEST_20261230.json").relative_to(BASE)).replace("\\","/"),"status":metrics["status"],"termination_reason":metrics["termination_reason"],"severed":severed,"last_accepted_cycle":metrics["last_accepted_cycle"],"final_accepted":metrics["final_accepted"],"peak_comp":refpeaks,"crack_size_largest":ma["largest_components"][0]["size"] if ma["largest_components"] else 0,"right_edge_exit_nodes":ma["right_edge_exit_nodes_d_ge_0p5"],"elements":metrics["elements"],"cost":metrics["cost"],"guard":{"attempts_total":metrics["guard"]["attempts_total_rows"],"rejected":len(rej),"local_patch_events":len(lp_events),"levels":lp_levels,"stop":cp.get("termination_reason")}})
    print("DONE",job["id"],job["case"],cp.get("status"),final["attempt_id"],final_pt,pct,"severed",severed)
(BASE/"ALL_FOUR_LP_HARVEST_SUMMARY_20261230.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
print("ALL_DONE")
