import json, csv, hashlib
from pathlib import Path
from PIL import Image
R = Path(r"D:\Master thesis\autonomous-driver-v1")
p = R / "results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/case3_real_v21disc4l0_r1"
rs = json.loads((p/"run_summary.json").read_text())
fh = json.loads((p/"full_history.json").read_text())["rows"]
cyc = [r for r in fh if r.get("kind") == "CYCLE_ATTEMPT"]
acc = [r for r in cyc if r.get("accepted") is True]
rej = [r for r in cyc if r.get("accepted") is not True]
cr = list(csv.DictReader((p/"cycle_cost_breakdown.csv").open()))
peak = rs["peak_rf2_kN"]
halving = []
for r in rej:
    halving.append({
        "cycle": r.get("cycle"), "attempt_id": r.get("attempt_id"),
        "halving_level": r.get("halving_level"), "advance_mm": r.get("advance_mm"),
        "target_u2_mm": r.get("target_u2_mm"), "status": r.get("status"),
        "accepted": r.get("accepted"), "rejection_reason": r.get("rejection_reason"),
        "rf2_end_kN": r.get("rf2_end_kN"), "rf2_hold_end_jump_pct": r.get("rf2_hold_end_jump_pct"),
        "rf2_pct_of_peak": r.get("rf2_pct_of_peak"), "e_fr_hold_end_jump_pct": r.get("e_fr_hold_end_jump_pct"),
        "d_healing_count": r.get("d_healing_count"), "h_healing_count": r.get("h_healing_count"),
        "elems": r.get("elems"), "solver_wall_sec": r.get("solver_wall_sec"),
        "increments": r.get("total_increments"), "iterations": r.get("total_iterations"), "cutbacks": r.get("total_cutbacks"),
    })
# per-attempt cost rows mapping
cost_rows = [{k: x.get(k) for k in ("cycle","attempt_id","status","accepted","elems","total_cycle_sec","abaqus_solve_sec","rejection_reason") } for x in cr]
# composite h0..h3
figdir = p / "figures/cycle_mesh_damage"
imgs = []
for r in rej:
    aid = r.get("attempt_id")
    matches = sorted(figdir.glob(f"*{aid}*.png"))
    if matches: imgs.append(matches[0])
comp = None
if len(imgs) == 4:
    ims = [Image.open(x).convert("RGB") for x in imgs]
    w=max(i.width for i in ims); h=max(i.height for i in ims)
    img=Image.new("RGB",(2*w,2*h),"white")
    for i,im in enumerate(ims): img.paste(im,((i%2)*w,(i//2)*h))
    cp=figdir/"case3_c5_halving_h0_h3_composite.png"; img.save(cp)
    comp=str(cp.relative_to(R)).replace("\\","/")
def sha(x):
    h=hashlib.sha256(); h.update(Path(x).read_bytes()); return h.hexdigest().upper()
out = {
 "schema":"C3_V21DISC4L0_R1_HARVEST_20261223",
 "job_id":"1431213", "job_name":"PK_AUTODRV_C3_SINGLEJOB_EQ_V21DISC4L0_R1_MQ64",
 "evidence_dir":str(p.relative_to(R)).replace("\\","/"),
 "status":rs.get("status"), "termination_reason":rs.get("termination_reason"),
 "why_stopped":"4 cycle-5 attempts h0-h3 all rejected with identical Step-1 RF2 hold jump -7.1345157% (outside +/-5%); healing 0/0; max 3 halvings exhausted; peak 68.9% so snap exception ineligible (>40%). Halving mechanism worked (advance .00625 -> .003125 -> .0015625 -> .00078125); hold jump invariant under halving, so review stop.",
 "accepted_cycles_total":len(acc), "rejected_attempts_total":len(rej),
 "cycle5_halving_attempts":halving,
 "peak_rf2_kN":peak, "peak_vs_normal_pct":round((peak/0.793233-1)*100,3) if False else round((peak/5.134822-1)*100,3),
 "peak_vs_normal_baseline_pct":round((peak/5.134822-1)*100,3), "peak_vs_methodA_baseline_pct":round((peak/4.7237-1)*100,3),
 "terminal_rf2_kN":rs.get("final_rf2_kN"), "terminal_pct_peak":rs.get("final_rf2_pct_of_peak"),
 "severance_achieved":rs.get("severance_achieved"),
 "d_healing_accepted":sum(int(r.get("d_healing_count") or 0) for r in acc),
 "h_healing_accepted":sum(int(r.get("h_healing_count") or 0) for r in acc),
 "snap_exceptions":[],
 "elements_start_accepted":int(acc[0]["elems"]), "elements_max_accepted":max(int(r["elems"]) for r in acc),
 "elements_max_all_attempts":max(int(r["elems"]) for r in cyc),
 "cost_rows":len(cr), "cost_total_cycle_sec":round(sum(float(r.get("total_cycle_sec") or 0) for r in cr),3),
 "cost_solver_sec":round(sum(float(r.get("abaqus_solve_sec") or 0) for r in cr),3), "cost_includes_rejected":True,
 "cost_breakdown_rows":cost_rows,
 "qstat":json.loads((p/"harvest_audit.json").read_text()).get("qstat"),
 "composite_image":comp,
 "composite_sha256":sha(comp) if comp else None,
 "evidence_hashes":{fn:sha(p/fn) for fn in ["run_summary.json","full_history.csv","full_history.json","cycle_cost_breakdown.csv","harvest_audit.json","qstat_xf_1431213.mmaster02.txt"] if (p/fn).exists()}
}
o=R/"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R1_HARVEST_20261223.json"
o.write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
md=["# C3 V21DISC4L0 R1 harvest — 1431213", "",
    f"- Status: **{out['status']}** Exit0 mediumq wall 00:55:24 cput 00:54:18; term `{out['termination_reason']}`",
    f"- Total accepted/rejected: **{len(acc)}/{len(rej)}** (cycle5 h0-h3 all rejected)"]
for h in halving:
    md.append(f"  - {h['attempt_id']}: h{h['halving_level']}, advance {h['advance_mm']} mm, target {h['target_u2_mm']} mm, hold jump **{h['rf2_hold_end_jump_pct']}%**, RF2 {h['rf2_end_kN']} kN = {h['rf2_pct_of_peak']}% peak, reject `{h['rejection_reason']}`")
md.append(f"- Peak: **{peak} kN** = {out['peak_vs_normal_baseline_pct']}% vs Normal 5.134822 / {out['peak_vs_methodA_baseline_pct']}% vs MethodA 4.7237 (both FAIL 5%)")
md.append(f"- Terminal accepted c4: {out['terminal_rf2_kN']} kN = **{out['terminal_pct_peak']}% peak**, severed **NO**")
md.append(f"- Healing d/h: {out['d_healing_accepted']}/{out['h_healing_accepted']}; snaps 0; elems accepted {out['elements_start_accepted']}->{out['elements_max_accepted']}, all-attempt max {out['elements_max_all_attempts']}")
md.append(f"- Cost incl rejected: {out['cost_total_cycle_sec']} s total cycle ({out['cost_solver_sec']} s solver), rows {out['cost_rows']}")
md.append(f"- Why stopped: {out['why_stopped']}")
(R/"results/validation/adaptive_increment_controller_v1/C3_V21DISC4L0_R1_HARVEST_20261223.md").write_text("\n".join(md)+"\n",encoding="utf-8")
print(json.dumps({k:out[k] for k in ["status","termination_reason","accepted_cycles_total","rejected_attempts_total","peak_rf2_kN","peak_vs_normal_baseline_pct","peak_vs_methodA_baseline_pct","terminal_pct_peak","severance_achieved","elements_start_accepted","elements_max_accepted","elements_max_all_attempts","cost_rows","cost_total_cycle_sec","cost_solver_sec","composite_image"]},indent=2))
print("HALVING",json.dumps([{k:h[k] for k in ("attempt_id","halving_level","advance_mm","rf2_hold_end_jump_pct","rf2_pct_of_peak","ri")} for h in halving],indent=2) if False else json.dumps([{k:h[k] for k in ("attempt_id","halving_level","advance_mm","rf2_hold_end_jump_pct","rf2_pct_of_peak")} for h in halving]))
print("COST_ROWS",json.dumps(cost_rows,indent=2))
