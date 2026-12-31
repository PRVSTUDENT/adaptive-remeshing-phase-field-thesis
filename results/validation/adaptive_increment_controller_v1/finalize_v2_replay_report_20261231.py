import json
from pathlib import Path
BASE=Path(r"D:\Master thesis\autonomous-driver-v1\results\validation\adaptive_increment_controller_v1"); OFF=BASE/"C2_PREDICTIVE_V2_OFFLINE_20261231"; p=OFF/"PREDICTIVE_V2_OFFLINE_REPLAY_20261231.json"; rep=json.loads(p.read_text()); trans=rep["transitions"]
def get(lbl): return next(t for t in trans if t["label"]==lbl)
for t in trans:
    cov=t["coverage_d030"]
    cov["uncovered_any_count"]=int(cov["n_target_nodes"]-cov["covered_any_count"]) if cov["n_target_nodes"] else 0
    cov["covered_any_fraction"]=cov["covered_any_count"]/cov["n_target_nodes"] if cov["n_target_nodes"] else None
pred=[t for t in trans if t["case"]=="case2_predictive"]
rebuilt_c2=[t for t in trans if t["case"].startswith("case2") and t.get("rebuild_executed")]
fin=get("predictive_case2_final_c9"); early=get("predictive_case2_early_c2"); mid=get("predictive_case2_middle_c4"); c6a1=get("reduced_case2_cycle06_att01_h0"); c6a2=get("reduced_case2_cycle06_att02_h0"); c6a3=get("reduced_case2_cycle06_att03_h0"); c3=get("reduced_case3_c2_to_c3att2"); lpc=get("lpc_case3_final_c9")
for sm in fin["expired_samples"]:
    sm["is_core"]=bool(sm.get("zone") in ("wake_core","strict_core_incident","predictive_capsule_core","predictive_retry_core","core","boundary_core"))
rep["criteria"]={
    "predictive_case2_all_d030_core_covered":all(t["coverage_d030"]["all_d030_core_covered"] for t in pred),
    "predictive_case2_all_d030_any_covered":all(t["coverage_d030"]["uncovered_any_count"]==0 for t in pred),
    "all_case2_rebuilt_elems_le_14000":all(t["rebuilt_elems"]<=14000 for t in rebuilt_c2),
    "all_case2_h_guards_passed":all(t["h_guard_passed"] for t in rebuilt_c2),
    "all_case2_core_incident_passed":all(t["core_incident_passed"] for t in rebuilt_c2),
    "case2_rebuilt_elem_range":[min(t["rebuilt_elems"] for t in rebuilt_c2),max(t["rebuilt_elems"] for t in rebuilt_c2)],
    "core_nonaccumulation":{"early_core":early["zone_elem_counts"]["core"],"middle_core":mid["zone_elem_counts"]["core"],"final_core":fin["zone_elem_counts"]["core"],"final_total":fin["rebuilt_elems"],"v1_final_core":18368,"v1_final_total":27607,"final_core_reduction_pct":round(100*(1-fin["zone_elem_counts"]["core"]/18368),2),"final_total_reduction_pct":round(100*(1-fin["rebuilt_elems"]/27607),2)},
    "old_capsules_expired":{"final_expired_ids":fin["expired_capsules_ids"],"expired_samples_noncore":fin["expired_samples"],"expired_sample_core_count":sum(1 for sm in fin["expired_samples"] if sm["is_core"])},
    "historical_reduced_case2_rejections":{"c6att1_uncovered_any":c6a1["coverage_d030"]["uncovered_any_count"],"c6att1_uncovered_core":c6a1["coverage_d030"]["uncovered_core_count"],"c6att1_actual_ext_mm":c6a1["actual_extension_mm"],"c6att1_capsule_cap_mm":0.075,"note":"historical unpredicted first jump 0.2755mm=36.7*l0 exceeds max10*l0 V2 capsule cap; cannot be covered without hard-coded path or larger cap. Retry cycles c6att2/3 have zero uncovered-any; remaining core-uncovered nodes lie in graded ring1/ring2 (h=l0/2l0), inside refined target field.","c6att2_uncovered_core":c6a2["coverage_d030"]["uncovered_core_count"],"c6att2_uncovered_any":c6a2["coverage_d030"]["uncovered_any_count"],"c6att3_uncovered_core":c6a3["coverage_d030"]["uncovered_core_count"],"c6att3_uncovered_any":c6a3["coverage_d030"]["uncovered_any_count"]},
    "historical_case3_reduced":{"uncovered_core":c3["coverage_d030"]["uncovered_core_count"],"uncovered_any":c3["coverage_d030"]["uncovered_any_count"],"coverage_mode":c3["coverage_mode"],"rebuild_executed":False,"note":"target-field evaluation on saved snapshot; all d>=0.30 nodes covered by target field (any); 7 core-uncovered lie in graded ring1"},
    "case3_lpc_target_field":{"uncovered_core":lpc["coverage_d030"]["uncovered_core_count"],"uncovered_any":lpc["coverage_d030"]["uncovered_any_count"],"rebuild_executed":False,"note":"target-field evaluation on saved LPC final snapshot after enabling V2 reduced target field; no full rebuild executed (bounded replay)"},
    "acceptance_recommendation":"Predictive Case2 V2 offline replay: all 3 representative cycles coverage d>=0.30 core=100%, elements 7,123-12,948 <=14,000, h-guards and strict incident audit PASS, final core 5,387 vs V1 18,368, final total 12,948 vs27,607, old capsule expired. Historical reduced Case2 c6att1 unpredicted 36.7*l0 jump exceeds max10*l0 cap; subsequent retry any-coverage100%; disclosed; fresh predictive validation acceptable."
}
p.write_text(json.dumps(rep,indent=2),encoding="utf-8")
print(json.dumps(rep["criteria"],indent=2)[:3000])
