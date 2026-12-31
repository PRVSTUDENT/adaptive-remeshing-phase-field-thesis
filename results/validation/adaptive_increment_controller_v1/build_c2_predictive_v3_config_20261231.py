import copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=ROOT/"results/validation/adaptive_increment_controller_v1"; CFG=HERE/"autonomous_driver_configs"; sys.path.insert(0,str(HERE)); import autonomous_driver_v1 as core
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
src=CFG/"case2_consolidated_v2_d030_predictive_v2_r1.json"; cfg=copy.deepcopy(json.loads(src.read_text(encoding="utf-8")))
cfg["title"]="CASE2 PREDICTIVE V3 fresh validation: report-base retained V2 rebuild/expiry/downgrade/wake/strict/budget + no-subnominal adaptive advance + pre-solve predicted-extent audit + early-abort feed + larger safe increments"
cfg["status"]="CONFIGURED_PREDICTIVE_V3_CASE2_R1"; cfg["variant"]="CASE2_V2_D030_PB_LPC_REDUCED_PREDICTIVE_V3_R1"
pc=cfg["cycle"]["predictive_refinement"]
pc["version"]="v3"; pc["v3_enabled"]=True
presolve={"enabled":True,"policy":"predicted_previous_extension_rate_x_advance_plus_4l0_before_solve","margin_l0_mult":4.0,"enlarge_before_solve":True,"lateral_recompute_on_enlarge":True,"never_coarsen_active_core":True}
early={"enabled":True,"policy":"abort_on_live_damage_outside_refined_or_coarse_ahead_or_coarse_incident","feed_filename":"early_abort_live_metrics.json","poll_interval_sec":30.0,"damage_threshold":0.30,"coarse_ahead_threshold_elems":1,"coarse_incident_threshold_elems":1,"remedy":"local_patch_then_enlarge_before_resolve","note":"Backend polls the sidecar live-increment metrics feed during Abaqus wait and aborts via SIGKILL/terminate; offline evaluator tested. Live ODB-to-feed producer is external/optional; absent feed leaves normal solve untouched."}
solver_inc={"step2_num_increments":40,"step2_max_u2_increment_mm":2.0e-5,"offline_downsample_peak_rel_error_pct":-0.0011939922,"offline_source":"1432575 all-attempt RF-u fine traces; every-2nd increment peak 0.56281103 vs 0.56281775 kN"}
v3={"enabled":True,"version":"v3","policy":"report_case2_base_keep_v2_only_no_subnominal_presolve_audit_early_abort",
    "report_case2_base":{"local_artifact_exact_match_found":False,"disclosure":"No local artifact with 2.52 h / -0.5% peak Case2 found; base config derives from Case2 reduced/V2 lineage with the KEEP-V2 feature subset per instruction. Report baseline settings cannot be independently reverified locally."},
    "keep_from_v2":["rebuild_target_field_each_cycle","old_capsule_expiry_downgrade","hole_annulus_downgrade_after_mature_arrival","narrow_1p5_l0_wake","strict_d030_incident_audit","element_budget_target_14000_review_16000"],
    "removed_from_v2":["proactive_adaptive_advance_reduction_below_nominal","small_adaptive_steps_0p25_to_0p5_nominal"],
    "presolve_audit":presolve,"early_abort":early,"solver_increments":solver_inc}
pc["v3"]=v3; pc["presolve_audit"]=presolve; pc["early_abort"]=early
aa_common={"enabled":True,"v3_enabled":True,"nominal_advance_mm":0.0006,"min_factor":1.0,"max_factor":1.25,
           "restore_multiplier":1.25,"low_growth_streak_required":2,"target_extension_l0_mult":6.0,
           "small_extension_fraction":0.5,"allow_subnominal_reduction":False,
           "rollback_protocol":{"policy":"half_advance_only_after_actual_gate_breach","halving_factors":[0.5,0.25,0.125],"max_halvings":3,"normal_min_factor":1.0},
           "policy":"predictive_adaptive_advance_v3_nominal_or_larger_no_subnominal","advance_factor":1.0,"min_advance_mm":7.5e-5}
pc["adaptive_advance"]=copy.deepcopy(aa_common); cfg["cycle"]["adaptive_advance"]=copy.deepcopy(aa_common)
cfg["cycle"]["max_halvings"]=3; cfg["cycle"]["hold_gate_pct"]=5.0; cfg["cycle"]["severance"]["rf2_fraction_of_peak"]=0.05
cfg["cycle"]["step2_num_increments"]=40; cfg["cycle"]["step2_max_u2_increment_mm"]=2.0e-5
assert cfg["cycle"]["documented_snap_accept"]["enabled"] is True
assert cfg["cycle"]["step2_settle_frac"]==0.49 and cfg["cycle"]["step2_ramp"]=="cosine"
assert pc["v2"]["element_budget"]["target_max"]==14000 and pc["v2"]["element_budget"]["review_max"]==16000
out=CFG/"case2_consolidated_v2_d030_predictive_v3_r1.json"; out.write_text(json.dumps(cfg,indent=2)+"\n",encoding="utf-8",newline="\n")
loaded=core.load_case_config(path=out); core.validate_case_config(loaded)
diff=[]
def walk(a,b,p=""):
 if isinstance(a,dict) and isinstance(b,dict):
  for k in sorted(set(a)|set(b)):
   if k not in a or k not in b: diff.append((p+"/"+k,"missing")); continue
   walk(a[k],b[k],p+"/"+k)
 elif a!=b: diff.append((p,a,b))
walk(json.loads(src.read_text()),loaded)
print("CONFIG",out.name,"SHA",sha(out),"VALIDATED","DIFF_COUNT",len(diff))
for d in diff[:40]: print("DIFF",d)
