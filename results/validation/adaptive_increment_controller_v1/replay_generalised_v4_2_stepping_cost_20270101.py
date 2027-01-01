import copy,json,math,sys
from pathlib import Path
B=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); sys.path.insert(0,str(B)); import autonomous_driver_v1 as drv, autonomous_driver_abaqus as abq
C2=json.loads((B/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_generalised_r1.json").read_text()); C3=json.loads((B/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_2_generalised_r1.json").read_text())
O2=json.loads((B/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_1_generalised_r1.json").read_text()); O3=json.loads((B/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_1_generalised_r1.json").read_text())
hist=[("case2_v1_1432534",C2,O2,B/"three_job_status_images_20261231/1432534/full_history.json"),("case2_v2_1432575",C2,O2,B/"harvest_1432575_20261231/full_history.json"),("case2_v3_1432622",C2,O2,B/"harvest_1432622_final_20261231/full_history.json"),("case2_v4_1432636",C2,O2,B/"fail_1432636_20261231/full_history.json"),("case3_reduced_c10_1432524",C3,O3,B/"harvest_1432524_20261231/full_history.json"),("case3_reduced_final_v41_1432613",C3,O3,B/"harvest_1432613_final_20261231/full_history.json"),("case3_lpc_1432180",C3,O3,B/"harvest_1432180_20261231/full_history.json")]
def replay(nm,cfg,old,p):
 if not p.exists(): return {"key":nm,"missing":True}
 rows=json.loads(p.read_text())["rows"]; acc=[(i,r) for i,r in enumerate(rows) if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]
 donor=next((r for r in rows if r.get("kind")=="COARSE_DONOR"),{}); donor_u2=drv._clean_float(donor.get("u2_end_mm",donor.get("u2_mm")))
 if donor_u2 is None and acc: donor_u2=max(0.0,float(acc[0][1].get("u2_end_mm") or 0.0)-float(cfg["cycle"]["u2_advance_mm"])*0.5)
 final_u2=float(acc[-1][1].get("u2_end_mm") or 0.0) if acc else donor_u2 or 0.0; nominal=float(cfg["cycle"]["u2_advance_mm"])
 decs=[]; phases=[]; fine=coarse=0
 for idx,r in acc:
  sel=drv.adaptive_advance_selection(cfg,rows[:idx],nominal); st=sel.get("stepping_decision") or {}; ph=st.get("phase"); phases.append(ph); fine+=ph=="fine"; coarse+=ph=="coarse"
  decs.append({"cycle":int(r.get("cycle") or 0),"recorded_attempt":r.get("attempt_id"),"phase":ph,"reasons":st.get("reasons"),"growth_ratio":st.get("growth_ratio"),"adaptive_weight":st.get("adaptive_weight"),"advance_factor":st.get("advance_factor"),"advance_mm":sel.get("advance_mm"),"step2_num_increments":st.get("step2_num_increments"),"step2_max_u2_increment_mm":st.get("step2_max_u2_increment_mm")})
 # predict cycles and increments to same final u2 using decision sequence (repeat last if needed)
 dist=max(0.0,final_u2-(donor_u2 or 0.0)); cum=0.0; pred_cycles=0; pred_inc=0; per=[]; cur=donor_u2 or 0.0; adv_seq=[d["advance_mm"] for d in decs if d.get("advance_mm")]
 while cum<dist-1e-12 and pred_cycles<500:
  d=decs[min(pred_cycles,len(decs)-1)] if decs else {"step2_num_increments":80,"step2_max_u2_increment_mm":1e-5,"advance_mm":nominal*0.5,"phase":"fine"}
  adv=float(adv_seq[pred_cycles]) if pred_cycles<len(adv_seq) else float(d.get("advance_mm") or nominal*0.5)
  target=cur+adv; cyc=copy.deepcopy(cfg["cycle"]); cyc["step2_ramp"]="linear_hold"; nbase=int(d.get("step2_num_increments") or 80); maxd=float(d.get("step2_max_u2_increment_mm") or 1e-5)
  sub=abq.plan_step2_subdivision(cyc,cur,target,nbase,maxd); n=sub["step2_num_increments"]; pred_cyc_inc=n
  per.append({"pred_cycle":pred_cycles+1,"phase":d.get("phase"),"advance_mm":adv,"n_eff":n,"maxdu2":maxd}); pred_inc+=n; cur=target; cum+=adv; pred_cycles+=1
 # baseline V4.1 all-fine cosine from same donor/final using fine advance .5 nominal, max_du2=1e-5 and old cosine table
 base_adv=nominal*0.5; cur=donor_u2 or 0.0; base_cycles=0; base_inc=0; oldcyc=copy.deepcopy(old["cycle"]); oldcyc["step2_ramp"]="cosine"; oldcyc["step2_settle_frac"]=float(old["cycle"].get("step2_settle_frac",0.49)); oldcyc["step2_num_increments"]=int(old["cycle"].get("step2_num_increments",8))
 while (final_u2-cur)>1e-12 and base_cycles<500:
  target=cur+base_adv; sub=abq.plan_step2_subdivision(oldcyc,cur,target,80,1e-5); base_inc+=sub["step2_num_increments"]; cur=target; base_cycles+=1
 out={"key":nm,"history":str(p.relative_to(B)).replace("\\","/"),"accepted_cycles":len(acc),"fine_activation_count":fine,"coarse_activation_count":coarse,"phase_sequence":phases,"decisions":decs,"predicted":{"cycles_same_final_u2":pred_cycles,"total_increments":pred_inc,"increments_per_cycle":per,"donor_u2":donor_u2,"final_u2":final_u2,"relative_cost_proxy_vs_v41_cosine_baseline":round(pred_inc/base_inc,4) if base_inc else None,"baseline_v41_cosine_all_fine":{"cycles":base_cycles,"total_increments":base_inc}},"cost_proxy":{"note":"Relative increment work proxy; actual walltime depends on solver increment cost and cutbacks; no live time guarantee."}}
 if cfg is C3 and base_inc: out["cost_proxy"]["estimated_case3_solver_sec_proxy_using_1432640_3p571s_per_inc"]=round(pred_inc*3.571,2)
 return out
rep={"schema":"GENERALISED_V4_2_STEPPING_COST_REPLAY_20270101_V1","date":"2027-01-01","config_sha256":{"case2":drv.sha256_upper_file(B/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_generalised_r1.json"),"case3":drv.sha256_upper_file(B/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_2_generalised_r1.json")},"cycle1_3847_audit":{"job":"1432640 V4.1 Case3 cycle1 h0","u2_hold_mm":0.042878874,"u2_target_mm":0.055378873999999995,"advance_mm":0.0125,"max_du2_mm":1e-5,"phase":"fine","reasons_observed":["PEAK_INITIATION_NOT_PASSED","RF_NEAR_LOCAL_PEAK","TIP_WITHIN_6L0_OF_BOUNDARY (missing donor tip fallback bug)"],"cutbacks":"0; uniform dt required; no cutbacks needed","cosine_settle_frac":0.49,"cosine_ramp_points":41,"normalized_cosine_max_slope":0.6944948184,"linear_hold_normalized_slope":0.2257,"slope_inflation_factor":3.076,"old_required_increments":3847,"old_bound_max_du2":9.997489e-6,"old_inc_limit":4909,"new_linear_hold_fine_advance_0.00625_retry_increments":625,"new_linear_hold_fine_advance_0.0125_increments":1250,"new_inc_limits":[882,1663]},"replay":[replay(*h) for h in hist],"policy":"Fine only near initiation/peak, rapid growth, new hotspot, obstacle/boundary<=6*l0, RF second rise/meaningful sign change, or initial disc; coarse when triggers clear with growth-rate adaptive weight; linear_hold amplitude preserves max_du2 bound and eliminates cosine+settle 3.076x peak-slope inflation."}
outp=B/"GENERALISED_V4_2_STEPPING_COST_REPLAY_20270101.json"; outp.write_text(json.dumps(rep,indent=2)+"\n",encoding="utf-8")
print("WROTE",outp)
for x in rep["replay"]: print(x["key"],"fine/coarse",x.get("fine_activation_count"),x.get("coarse_activation_count"),"pred",x.get("predicted",{}).get("cycles_same_final_u2"),x.get("predicted",{}).get("total_increments"),"ratio",x.get("predicted",{}).get("relative_cost_proxy_vs_v41_cosine_baseline"),"base",x.get("predicted",{}).get("baseline_v41_cosine_all_fine"))
