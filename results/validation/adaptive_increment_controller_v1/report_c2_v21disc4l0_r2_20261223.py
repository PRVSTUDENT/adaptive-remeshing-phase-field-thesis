import json, csv, hashlib
from pathlib import Path
from PIL import Image
R=Path(r"D:\Master thesis\autonomous-driver-v1")
p=R/"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case2_real_v21disc4l0_r2"
rs=json.loads((p/"run_summary.json").read_text())
fh=json.loads((p/"full_history.json").read_text())["rows"]
cyc=[r for r in fh if r.get("kind")=="CYCLE_ATTEMPT"]
acc=[r for r in cyc if r.get("accepted") is True]
rej=[r for r in cyc if r.get("accepted") is not True]
cr=list(csv.DictReader((p/"cycle_cost_breakdown.csv").open()))
peak=rs["peak_rf2_kN"]
hs=[{k:r.get(k) for k in ("cycle","attempt_id","halving_level","advance_mm","status","rejection_reason","rf2_end_kN","rf2_pct_of_peak","rf2_hold_end_jump_pct","d_healing_count","h_healing_count","elems")} for r in rej]
# composite selected cycles
figdir=p/"figures/cycle_mesh_damage"
imgs=[]
for cname in ["cycle_01_","cycle_10_","cycle_19_","cycle_20_cycle20_att01_h0"]:
    m=[x for x in sorted(figdir.glob("*.png")) if cname in x.name or x.name.startswith(cname)]
    if m: imgs.append(m[0])
if len(imgs)==4:
    ims=[Image.open(x).convert("RGB") for x in imgs]
    w=max(i.width for i in ims); h=max(i.height for i in ims)
    img=Image.new("RGB",(2*w,2*h),"white")
    for i,im in enumerate(ims): img.paste(im,((i%2)*w,(i//2)*h))
    comp=figdir/"case2_r2_selected_cycles_composite.png"; img.save(comp)
else: comp=None
def sha(x):
 import hashlib
 h=hashlib.sha256(); h.update(Path(x).read_bytes()); return h.hexdigest().upper()
out={"schema":"C2_V21DISC4L0_R2_HARVEST_20261223","job_id":"1431215","job_name":rs.get("job_name"),
 "evidence_dir":str(p.relative_to(R)).replace("\\","/"),"status":rs.get("status"),"termination_reason":rs.get("termination_reason"),
 "accepted_cycles_total":len(acc),"rejected_attempts_total":len(rej),
 "rejected_attempts":hs,
 "peak_rf2_kN":peak,"peak_vs_normal_pct":round((peak/0.544716-1)*100,3),"peak_vs_methodA_pct":round((peak/0.597955-1)*100,3),
 "peak_5pct_normal_pass":abs(peak/0.544716-1)<=0.05,"peak_5pct_methodA_pass":abs(peak/0.597955-1)<=0.05,
 "terminal_rf2_kN":rs.get("final_rf2_kN"),"terminal_pct_peak":rs.get("final_rf2_pct_of_peak"),"severance_achieved":rs.get("severance_achieved"),
 "d_healing_accepted":sum(int(r.get("d_healing_count") or 0) for r in acc),"h_healing_accepted":sum(int(r.get("h_healing_count") or 0) for r in acc),
 "snap_exceptions":[],
 "elements_start_accepted":int(acc[0]["elems"]),"elements_max_accepted":max(int(r["elems"]) for r in acc),"elements_max_all_attempts":max(int(r["elems"]) for r in cyc if r.get("elems") is not None),
 "cost_rows":len(cr),"cost_total_cycle_sec":round(sum(float(r.get("total_cycle_sec") or 0) for r in cr),3),"cost_solver_sec":round(sum(float(r.get("abaqus_solve_sec") or 0) for r in cr),3),
 "qstat":json.loads((p/"harvest_audit.json").read_text()).get("qstat"),
 "why_stopped":"Cycle 20 h0-h3 all rejected hold-only RF2_HOLD_JUMP -69.6110% (identical at all halvings, healing 0/0, RF2 end 9.55-9.79% peak); max 3 halvings exhausted; old config case2_v11 had documented_snap_accept disabled so no snap acceptance; terminal accepted cycle19 32.4511% peak not severed.",
 "composite_image":str(comp.relative_to(R)).replace("\\","/") if comp else None,
 "composite_sha256":sha(comp) if comp else None,
 "figures":len(list(figdir.glob("*.png"))),"snapshots":len(list(p.rglob("mesh_damage_snapshot.json")))}
o=R/"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R2_HARVEST_20261223.json"
o.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
md=["# C2 V21DISC4L0 R2 harvest — 1431215","",
 f"- Status: **{out['status']}** Exit0 mediumq wall 01:47:04 cput 01:44:07; term `{out['termination_reason']}`",
 f"- Accepted/rejected total: **{len(acc)}/{len(rej)}** (1 interrupted cycle6 h0 from owner qdel; cycle20 h0-h3 rejected)",
 f"- Peak: **{peak} kN** = {out['peak_vs_normal_pct']}% vs Normal 0.544716 (PASS 5%) / {out['peak_vs_methodA_pct']}% vs MethodA 0.597955 (FAIL 5%)",
 f"- Terminal accepted cycle19: {out['terminal_rf2_kN']} kN = **{out['terminal_pct_peak']}% peak**, severed **NO**",
 f"- Healing d/h: {out['d_healing_accepted']}/{out['h_healing_accepted']}; snaps 0; elems {out['elements_start_accepted']}->{out['elements_max_accepted']}",
 f"- Cost incl rejected: {out['cost_total_cycle_sec']} s total cycle ({out['cost_solver_sec']} s solver), rows {out['cost_rows']}",
 f"- Rejections: cycle20 h0-h3 advances 1.5e-4, 7.5e-5, 3.75e-5, 1.875e-5 mm; all hold **-69.6110%**; RF2 {hs[1]['rf2_pct_of_peak']:.4f}-{hs[-1]['rf2_pct_of_peak']:.4f}% peak; healing 0/0."]
(R/"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R2_HARVEST_20261223.md").write_text("\n".join(md)+"\n",encoding="utf-8")
print(json.dumps({k:out[k] for k in ["status","accepted_cycles_total","rejected_attempts_total","peak_rf2_kN","peak_vs_normal_pct","peak_vs_methodA_pct","terminal_pct_peak","severance_achieved","elements_start_accepted","elements_max_accepted","cost_rows","cost_total_cycle_sec","cost_solver_sec","figures","snapshots","composite_image"]},indent=2))
