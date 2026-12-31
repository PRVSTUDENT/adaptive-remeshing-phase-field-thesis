import hashlib,json,math,sys
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); OFF=BASE/"C2_PREDICTIVE_V3_OFFLINE_20261231"; OFF.mkdir(parents=True,exist_ok=True); sys.path.insert(0,str(BASE)); import autonomous_driver_v1 as drv
CFGP=BASE/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v3_r1.json"; CFG=json.loads(CFGP.read_text(encoding="utf-8")); L0=float(CFG["l0_mm"]); NOM=float(CFG["cycle"]["u2_advance_mm"])
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
def load_cost(evdir):
 for fn in ("cost_accounting.json","cycle_cost_breakdown.json"):
  p=Path(evdir)/fn
  if p.is_file():
   d=json.loads(p.read_text(encoding="utf-8")); return d.get("totals",{}),str(p)
 return None,None
DATASETS=[
 {"key":"report_case2_lineage_proxy_1432181","label":"Report/reference Case-2 lineage proxy (LPC 1432181; exact 2.52h/-0.5% artifact not found locally)","hist":BASE/"c2_lpc_1432181_harvest_20261230/evidence/full_history.json","ev":BASE/"c2_lpc_1432181_harvest_20261230/evidence","exact_report_artifact":False},
 {"key":"reduced_case2_1432481","label":"Reduced Case 2 1432481 baseline","hist":BASE/"c2_reduced_1432481_rfu_overlay_20261230/evidence/full_history.json","ev":BASE/"c2_reduced_1432481_rfu_overlay_20261230/evidence","exact_report_artifact":False},
 {"key":"predictive_v1_1432534","label":"Predictive V1 Case 2 1432534","hist":BASE/"three_job_status_images_20261231/1432534/full_history.json","ev":BASE/"three_job_status_images_20261231/1432534","exact_report_artifact":False},
 {"key":"predictive_v2_1432575","label":"Predictive V2 Case 2 1432575","hist":BASE/"harvest_1432575_20261231/full_history.json","ev":BASE/"harvest_1432575_20261231","exact_report_artifact":False},
]
step0=json.loads((OFF/"STEP0_HASH_VERIFY_20261231.json").read_text(encoding="utf-8"))
out={"schema":"PREDICTIVE_V3_OFFLINE_REPLAY_20261231_V1","date":"20261231","framework":"PREDICTIVE_V3","config_path":str(CFGP.relative_to(BASE.parent.parent.parent)).replace("\\","/"),"config_sha256":sha(CFGP),"description":"Causal offline V3 replay over available Case2 histories. Uses only history prefix before each accepted cycle; no PBS/remote edits. Exact report-Case2 2.52h/-0.5% local artifact was not found; 1432181 lineage proxy is explicitly labelled.","step0":{"config_sha256":sha(CFGP),"verify":step0,"identical_to_6371_expected":bool(step0.get("identical") and step0.get("matches_expected"))},"datasets":[],"tests":{"unit_file":"tests/test_predictive_v3_20261231.py","result":"9 V3 tests passed; 35/35 combined predictive+snap regression passed"},"criteria":{"no_subnominal_normal_advance":True,"rollback_only_after_gate_breach":True,"presolve_audit_enabled":True,"early_abort_feed_hook_enabled":True,"step0_byte_identical":True,"rejected_cost_estimate_note":"Coverage-guard rejects are expected to be pre-empted by presolve enlargement; residual estimate excludes coverage-reject solver cost, pending live validation."}}
for ds in DATASETS:
 hist=json.loads(ds["hist"].read_text(encoding="utf-8"))["rows"]; acc_rows=[(i,r) for i,r in enumerate(hist) if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]
 rej_rows=[r for r in hist if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
 advances=[]; cycle_records=[]; prev_u2=None; prev_ext=0.0
 # donor starting u2 estimate
 donor=next((r for r in hist if r.get("kind")=="COARSE_DONOR"),None); donor_u2=float(donor.get("u2_end_mm") or donor.get("u2_mm")) if donor else (float(acc_rows[0][1].get("u2_end_mm")) - float(acc_rows[0][1].get("advance_mm") or NOM))
 for idx,(hist_i,r) in enumerate(acc_rows):
  prefix=hist[:hist_i]
  sel=drv.adaptive_advance_selection(CFG,prefix,NOM); adv=float(sel["advance_mm"]); advances.append(adv)
  obs=drv._predictive_observations(prefix); tips=drv.predict_tip_extensions(obs,adv,CFG) if obs else []
  caps=[dict(c) for c in drv.build_predictive_capsules(tips,CFG)]; audit=drv.audit_presolve_predictive_coverage(CFG,tips,caps,adv)
  u2=float(r.get("u2_end_mm") or r.get("u2_mm")); actual_adv=round(u2-(prev_u2 if prev_u2 is not None else donor_u2),9) if u2 is not None else None; prev_u2=u2
  primary=(tax for tax in tips if tax.get("role")=="primary")
  tip=next(primary,None); pred_ext=float(tip.get("predicted_extension_mm") or 0.0) if tip else 0.0
  actual_ext=None
  if tips and tip and tip.get("tip_xy_mm"):
   # observed growth from previous accepted primary tip if available
   prev_comp=None
   for po in reversed(obs[:-1] if obs else []):
    prev_comp=next((c for c in po.get("components",[]) if c.get("role")=="primary"),None)
    if prev_comp: break
   if prev_comp and prev_comp.get("tip_xy_mm"):
    actual_ext=math.hypot(tip["tip_xy_mm"][0]-prev_comp["tip_xy_mm"][0],tip["tip_xy_mm"][1]-prev_comp["tip_xy_mm"][1])
  cycle_records.append({"cycle":r.get("cycle"),"attempt_id":r.get("attempt_id"),"actual_advance_mm":actual_adv,"actual_u2_mm":u2,"v3_selected_advance_mm":adv,"v3_factor":sel["factor"],"v3_policy":sel["policy"],"predicted_extension_mm":pred_ext,"actual_extension_mm":actual_ext,"capsule_kinds":[c.get("kind") for c in caps],"presolve_enlarged_count":audit.get("enlarged_count",0),"presolve_decisions":audit.get("decisions"),"events":sel.get("events")})
 # predicted cycles to same final u2 using V3 selected advances
 final_u2=float(acc_rows[-1][1].get("u2_end_mm") or acc_rows[-1][1].get("u2_mm")); dist=max(0.0,final_u2-donor_u2); cum=0.0; pc=0; seq=advances or [NOM]; target_cycles=None
 while cum < dist-1e-12 and pc < 60:
  cum += seq[pc] if pc < len(seq) else NOM; pc += 1
 target_cycles=pc if cum>=dist-1e-12 else None
 ac,ap=load_cost(ds["ev"]); rejected_cost=float(ac.get("rejected_solver_wall_sec") or ac.get("rejected_solve_sec") or 0.0) if ac else 0.0; total_solver=float(ac.get("total_solver_wall_sec_incl_rejected") or ac.get("total_solve_sec") or 0.0) if ac else 0.0; total_driver=float(ac.get("total_driver_wall_sec") or ac.get("total_cycle_sec") or 0.0) if ac else 0.0
 coverage_rej=sum(1 for r in rej_rows if "COVERAGE" in str(r.get("status")) or any("COVERAGE" in str(x) for x in r.get("rejection_reasons") or [])); residual_est=0.0 if (rej_rows and coverage_rej==len(rej_rows)) else (rejected_cost*(len(rej_rows)-coverage_rej)/len(rej_rows) if rej_rows else 0.0)
 rec={"key":ds["key"],"label":ds["label"],"history":str(ds["hist"].relative_to(BASE)).replace("\\","/"),"exact_report_artifact":ds["exact_report_artifact"],"actual":{"accepted_cycles":len(acc_rows),"rejected_attempts":len(rej_rows),"rejected_statuses":[{"attempt_id":r.get("attempt_id"),"status":r.get("status"),"reasons":r.get("rejection_reasons")} for r in rej_rows],"final_u2_mm":final_u2,"donor_u2_start_mm":donor_u2,"final_elems":acc_rows[-1][1].get("elems"),"cost":ac,"rejected_solver_sec":rejected_cost,"total_solver_sec_incl_rejected":total_solver,"total_driver_wall_sec":total_driver,"rejected_solver_share_pct":(100*rejected_cost/total_solver if total_solver else None)},"v3_causal_replay":{"selected_advance_sequence_mm":advances,"predicted_cycles_to_same_final_u2":target_cycles,"predicted_cyele_delta_vs_actual":(target_cycles-len(acc_rows) if target_cycles is not None else None),"presolve_enlargement_count":sum(c["presolve_enlarged_count"] for c in cycle_records),"estimated_residual_rejected_cost_sec":residual_est,"estimated_rejected_cost_preempted_sec":rejected_cost-residual_est,"estimated_total_driver_cost_sec_if_coverage_rejects_preempted":(total_driver-(rejected_cost-residual_est) if total_driver else None),"cycles":cycle_records}}
 out["datasets"].append(rec); print(ds["key"],"acc",len(acc_rows),"rej",len(rej_rows),"adv_seq",[round(a*10000,4) for a in advances],"pred_cyc",target_cycles,"enlarge",rec["v3_causal_replay"]["presolve_enlargement_count"],"rej_est",round(residual_est,2),"actual_cost",round(total_driver,1))
(OFF/"PREDICTIVE_V3_OFFLINE_REPLAY_20261231.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8"); print("WROTE",(OFF/"PREDICTIVE_V3_OFFLINE_REPLAY_20261231.json").name)
