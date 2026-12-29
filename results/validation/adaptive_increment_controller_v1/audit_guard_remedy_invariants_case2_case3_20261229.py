import json,re,glob,os,ast
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"
files=[]
for p in BASE.rglob("full_history.json"):
    d=p.parent
    case=None
    for name in ("checkpoint.json","config_snapshot.json"):
        q=d/name
        if q.is_file():
            try:
                j=json.loads(q.read_text(encoding="utf-8")); case=j.get("case_id") or (j.get("config") or {}).get("case_id")
            except Exception: pass
            if case: break
    if not case:
        s=str(d).lower()
        if "case2" in s or "c2_" in s: case="case2"
        elif "case3" in s or "c3_" in s: case="case3"
    if case not in ("case2","case3"): continue
    files.append((d,p,case))
def split_reasons(r):
    raw=r.get("rejection_reasons")
    if raw is None: raw=r.get("rejection_reason")
    if isinstance(raw,list): toks=raw
    elif isinstance(raw,str) and raw.strip().startswith("["):
        try: toks=ast.literal_eval(raw)
        except Exception: toks=[x.strip(" []'\"") for x in raw.split(",")]
    else: toks=str(raw or "").split(";")
    return [str(x).strip() for x in toks if str(x).strip()]
def classify(tok):
    t=tok.strip()
    if not t: return None
    rules=[
      ("COVERAGE_DAMAGE_OUTSIDE_REFINED",t.startswith("COVERAGE_DAMAGE_OUTSIDE_REFINED")),
      ("COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED",t.startswith("COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED")),
      ("COVERAGE_SECONDARY_HOTSPOT",t.startswith("COVERAGE_SECONDARY_HOTSPOT")),
      ("COVERAGE_TIP_WITHIN_2L0_COARSE_BOUNDARY",t.startswith("COVERAGE_TIP_WITHIN_")),
      ("COVERAGE_COARSE_ELEMENT_AHEAD",t.startswith("COVERAGE_COARSE_ELEMENT_AHEAD") or t.startswith("COVERAGE_COARSE_AHEAD")),
      ("COVERAGE_GUARD_METRICS_MISSING",t.startswith("COVERAGE_GUARD_METRICS_MISSING")),
      ("COVERAGE_AHEAD_H_METRICS_MISSING",t.startswith("COVERAGE_AHEAD_H_METRICS_MISSING")),
      ("COVERAGE_TIP_BOUNDARY_DISTANCE_MISSING",t.startswith("COVERAGE_TIP_BOUNDARY_DISTANCE_MISSING")),
      ("COVERAGE_GUARD_COMPUTE_ERROR",t.startswith("COVERAGE_GUARD_COMPUTE_ERROR")),
      ("PATH_TIP_JUMP",t.startswith("PATH_TIP_JUMP")),
      ("PATH_TIP_REGRESSION",t.startswith("PATH_TIP_REGRESSION")),
      ("RF2_HOLD_JUMP",t.startswith("RF2_HOLD_JUMP")),
      ("E_EL_HOLD_JUMP",t.startswith("E_EL_HOLD_JUMP")),
      ("E_FR_HOLD_JUMP",t.startswith("E_FR_HOLD_JUMP")),
      ("DAMAGE_HEALING_COUNT",t.startswith("DAMAGE_HEALING_COUNT")),
      ("H_HEALING_COUNT",t.startswith("H_HEALING_COUNT")),
      ("STEP2_U2_REVERSAL",t.startswith("STEP2_U2") or "U2_REVERSAL" in t or "U2_MONOTONIC" in t),
      ("U2_STEP1_HOLD",t.startswith("U2_STEP1") or t.startswith("STEP1_U2")),
      ("HOLES_UNTOUCHED",t.startswith("HOLES_UNTOUCHED") or t.startswith("HOLE_CHECK")),
      ("SOLVER_FAILED",t.startswith("SOLVER_FAILED")),
      ("NONCONVERGENCE",t.startswith("NONCONVERGENCE") or t.startswith("SOLVER_NONCONVERGENCE")),
    ]
    for k,ok in rules:
        if ok: return k
    return re.sub(r"[0-9]+(?:\.[0-9]+)?","#",t)[:120]
agg={"case2":{"files":0,"accepted":0,"rejected":0,"status_counts":{},"reason_counts":{},"policy_counts":{},"stop_statuses":{},"termination_reasons":{},"aliases":[]},
     "case3":{"files":0,"accepted":0,"rejected":0,"status_counts":{},"reason_counts":{},"policy_counts":{},"stop_statuses":{},"termination_reasons":{},"aliases":[]}}
source_files=[]
for d,p,case in sorted(files,key=lambda x:str(x[0])):
    try: rows=json.loads(p.read_text(encoding="utf-8")).get("rows",[])
    except Exception: continue
    tag=str(d.relative_to(BASE)).replace("\\","/"); a=agg[case]; a["files"]+=1
    rec={"tag":tag,"file":str(p.relative_to(BASE)).replace("\\","/"),"accepted":0,"rejected":0,"reasons":{},"policies":{}}
    for r in rows:
        if r.get("kind")=="CYCLE_ATTEMPT":
            if r.get("accepted"): a["accepted"]+=1; rec["accepted"]+=1
            else:
                a["rejected"]+=1; rec["rejected"]+=1
                st=str(r.get("status") or "UNKNOWN"); a["status_counts"][st]=a["status_counts"].get(st,0)+1
                pol=str(r.get("coverage_rollback_policy") or "n/a"); a["policy_counts"][pol]=a["policy_counts"].get(pol,0)+1; rec["policies"][pol]=rec["policies"].get(pol,0)+1
                raw=r.get("rejection_reasons") or r.get("rejection_reason") or ""
                toks=[classify(x) for x in split_reasons(r)]
                for k in toks:
                    if k: a["reason_counts"][k]=a["reason_counts"].get(k,0)+1; rec["reasons"][k]=rec["reasons"].get(k,0)+1
    cp=None
    if (d/"checkpoint.json").is_file():
        try:
            cp=json.loads((d/"checkpoint.json").read_text(encoding="utf-8")); rec["checkpoint_status"]=cp.get("status"); rec["termination_reason"]=cp.get("termination_reason")
            if cp.get("status","").startswith("STOPPED"):
                a["stop_statuses"][cp["status"]]=a["stop_statuses"].get(cp["status"],0)+1
            if cp.get("termination_reason"):
                tr=re.sub(r"[0-9]+(?:\.[0-9]+)?","#",str(cp["termination_reason"]))[:160]
                a["termination_reasons"][tr]=a["termination_reasons"].get(tr,0)+1
        except Exception: pass
    if rec["accepted"] or rec["rejected"]: source_files.append(rec)
# running-job same-defect check from known current snapshots/checkpoints/history
RUN=[
 ("1431900 Case2 R10","c2_r10_1431900",BASE/"local_patch_migration_verify_20261229/c2_r10_1431900"),
 ("1431925 Case3 PBC","c3_pbc_1431925",BASE/"local_patch_migration_verify_20261229/c3_pbc_1431925"),
 ("1431927 Case3 PBEP","c3_pbep_1431927",BASE/"local_patch_migration_verify_20261229/c3_pbep_1431927"),
]
running=[]
for label,tag,d in RUN:
    rows=json.loads((d/"full_history.json").read_text(encoding="utf-8"))["rows"]; cp=json.loads((d/"checkpoint.json").read_text(encoding="utf-8")); conf=json.loads((d/"config_snapshot.json").read_text(encoding="utf-8"))["config"]
    rej=[r for r in rows if r.get("kind")=="CYCLE_ATTEMPT" and not r.get("accepted")]
    spatial=0; half_spatial=0; local_cfg=bool((conf.get("coverage_guard") or {}).get("local_patch",{}).get("enabled"))
    for r in rej:
        raw=r.get("rejection_reasons") or r.get("rejection_reason") or ""
        cats=[classify(x) for x in split_reasons(r)]
        is_sp=any(c in ("COVERAGE_DAMAGE_OUTSIDE_REFINED","COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED","COVERAGE_SECONDARY_HOTSPOT","COVERAGE_TIP_WITHIN_2L0_COARSE_BOUNDARY","COVERAGE_COARSE_ELEMENT_AHEAD") for c in cats)
        if is_sp:
            spatial+=1
            if r.get("coverage_rollback_policy")=="guard_half_advance": half_spatial+=1
    running.append({"job":label,"evidence_dir":str(d.relative_to(BASE)).replace("\\","/"),"accepted_cycles":cp.get("accepted_cycles"),"current_cycle":cp.get("current_cycle"),"current_attempt":cp.get("attempt_index"),"halving_level":cp.get("halving_level"),"coverage_enlarge_level":cp.get("coverage_enlarge_level"),"accepted_attempt":cp.get("donor",{}).get("attempt_id"),"config_has_local_patch":local_cfg,"history_rejected":len(rej),"spatial_coverage_rejections":spatial,"spatial_rejections_halved_only":half_spatial,"contains_same_defect":bool((not local_cfg) and spatial>0)})
remedies={
 "COVERAGE_DAMAGE_OUTSIDE_REFINED":{"class":"damage nodes outside refined region","remedy":"local_patch_retry around exact offending node coordinates (from solved rejected-attempt mesh); receiver refines containing/neighboring donor elements to h<=l0/2","can_fix":"hypothesis: workspace test_01 actual saved 1431902 att11 failure builds receiver and proves donor-local elements refined at exact coordinates; property test_01/test06; policy never guard_half_advance while local patch enabled","proof_tests":["test_guard_remedy_local_patch_invariants_v1.py::test_01_spatial_damage_never_halving_only_and_local_patch_changes_mesh","test_guard_remedy_local_patch_invariants_v1.py::test_06_hole_and_boundary_clearance_classification_identical","test_guard_remedy_local_patch_invariants_v1.py::test_07_local_patch_cap_stops_not_halves_for_spatial_violation"]},
 "COVERAGE_SECONDARY_HOTSPOT_OUTSIDE_REFINED":{"class":"secondary hotspot outside refined region","remedy":"local_patch_retry from secondary component centroid/outside-node coordinates; same receiver local domain mechanism","can_fix":"hypothesis: test_02 spec+policy proves exact secondary centers produced and non-halving selected; receiver consumes same generic local_patch spec","proof_tests":["test_guard_remedy_local_patch_invariants_v1.py::test_02_secondary_hotspot_policy_and_patch_centers"]},
 "COVERAGE_SECONDARY_HOTSPOT":{"class":"secondary hotspot component present","remedy":"local_patch_retry via secondary outside component coordinates; if no coords, fail-closed stop preserve-for-review","can_fix":"hypothesis: same secondary-component local patch branch; downstream receiver local refinement; test_02","proof_tests":["test_guard_remedy_local_patch_invariants_v1.py::test_02_secondary_hotspot_policy_and_patch_centers"]},
 "COVERAGE_TIP_WITHIN_2L0_COARSE_BOUNDARY":{"class":"tip within 2*l0 coarse refined boundary","remedy":"local_patch_retry with directional path-ahead centers from tip toward nearest coarse element centroid (plus l0 steps along direction)","can_fix":"hypothesis: test_03 proves tip+nearby forward centers; receiver refines elements within 4*l0 of centers; test_01 actual receiver local refinement; test_07 cap stop not halve","proof_tests":["test_guard_remedy_local_patch_invariants_v1.py::test_03_tip_within_2l0_policy_and_directional_centers","test_guard_remedy_local_patch_invariants_v1.py::test_01_spatial_damage_never_halving_only_and_local_patch_changes_mesh"]},
 "COVERAGE_COARSE_ELEMENT_AHEAD":{"class":"coarse elements ahead within 4*l0","remedy":"local_patch_retry centers at all coarse-ahead element centroids (and coarse-only fallback enlargement_path_ahead_retry after local patch cap)","can_fix":"hypothesis: test_04 proves centers+policy; existing large envelope tests still pass; local patch directly refines exact coarse elements","proof_tests":["test_guard_remedy_local_patch_invariants_v1.py::test_04_coarse_ahead_policy_local_or_enlarge_not_halve"]},
 "hole_boundary":{"class":"hole/boundary clearance classification","remedy":"coverage metrics and local patch use same hole_clearance/boundary-low-d exclusion; local patch builder skips hole-clearance exempt centers and only uses guard-eligible offending coords","can_fix":"property test_06 proves exempt hole center skipped, guard-eligible center retained, boundary low-d excluded metrics pass","proof_tests":["test_guard_remedy_local_patch_invariants_v1.py::test_06_hole_and_boundary_clearance_classification_identical"]},
 "receiver_h":{"class":"receiver h > l0/2 or h-guard exhaustion","remedy":"sufficient refinement passes (base+2*enlarge_level, +local patch bonus 2*patch_level) and nonfatal structured preprocessing failure; no silent PBS crash","can_fix":"existing saved 1431901 test proves cap>=18 at enlarge5 and SOLVER_FAILED/PREPROCESSING nonfatal; test_07 asserts cap18; existing suite 12/12 plus convergence 2/2 passed","proof_tests":["test_receiver_convergence_preprocessing_v1.py::test_01_case3_pb_enlarge5_receiver_iteration_headroom","test_receiver_convergence_preprocessing_v1.py::test_02_preprocessing_receiver_failure_is_nonfatal","test_guard_remedy_local_patch_invariants_v1.py::test_07_local_patch_cap_stops_not_halves_for_spatial_violation"]},
 "force_snap_healing":{"class":"force hold jump / physical snap / healing","remedy":"force-hold/snap remains gate rollback halving or documented-snap path only; healing rejects fail-closed; local_patch never triggered for gate/healing reasons","can_fix":"property test_05 proves hold-jump-like reason selects guard_half_advance (not local patch), empty coverage metrics produce no patch, healing rejects; existing guard suite passed","proof_tests":["test_guard_remedy_local_patch_invariants_v1.py::test_05_force_hold_jump_Healing_and_caps_remain_fail_closed","test_consolidated_guard_receiver_v1.py"]},
 "caps_checkpoint":{"class":"iteration/attempt caps and checkpoint/resume errors","remedy":"iteration-cap attempts counted only current resume_epoch; no inherited counting; checkpoint assertion hard fails on missing/mismatched checkpoint; no silent restart","can_fix":"existing epoch tests 2/2 passed; test_05 asserts missing checkpoint raises; remaining guard suite 12/12 passed","proof_tests":["test_iteration_cap_resume_epoch_v1.py::test_01_budget_is_per_resume_epoch_on_saved_r10_history","test_iteration_cap_resume_epoch_v1.py::test_02_epoch_zero_counts_current_fresh_attempts","test_guard_remedy_local_patch_invariants_v1.py::test_05_force_hold_jump_Healing_and_caps_remain_fail_closed"]},
 "solver_preproc":{"class":"preprocessing/solver exceptions","remedy":"structured SOLVER_FAILED/PREPROCESSING returned as rejected attempt; driver continues/terminates controllably, no unhandled PBS Exit1","can_fix":"existing convergence test_02 passes; test_01 actual receiver build succeeds after local patch","proof_tests":["test_receiver_convergence_preprocessing_v1.py::test_02_preprocessing_receiver_failure_is_nonfatal"]},
 "path_tip":{"class":"path-ahead tip jump/regression false positives","remedy":"primary continuous component tip with 36*l0 ahead/24*l0 jump envelope; secondary components recorded separately","can_fix":"existing primary-boundary saved test 2/2 passed","proof_tests":["test_v2_primary_component_boundary_v1.py::test_01_case3_c26_secondary_component_not_tip_jump","test_v2_primary_component_boundary_v1.py::test_02_case2_att8_primary_component_and_boundary_envelope"]},
 "missing_metrics":{"class":"coverage metrics missing/incomplete","remedy":"fail-closed: local patch not fabricated; stop/preserve for review if spatial reason lacks exact coordinates","can_fix":"test_05 returns None patch for empty spatial metrics; local patch unavailable branch stops preserve-for-review","proof_tests":["test_guard_remedy_local_patch_invariants_v1.py::test_05_force_hold_jump_Healing_and_caps_remain_fail_closed"]},
}
audit={"schema":"GUARD_REMEDY_INVARIANT_AUDIT_V1","date":"2026-12-29","scope":"all Case2/Case3 full_history.json files under results/validation/adaptive_increment_controller_v1 plus running 1431900/1431925/1431927 current evidence","framework_version":"CONSOLIDATED_GUARD_RECEIVER_V2_ALIGNED_D030_PB_LOCAL_PATCH","history_files_scanned":len(files),"source_files":len(source_files),"aggregate":agg,"running_jobs_same_defect_assessment":running,"remedy_enumeration":remedies,"code_audit":{"files":["results/validation/adaptive_increment_controller_v1/autonomous_driver_v1.py","results/validation/adaptive_increment_controller_v1/autonomous_driver_abaqus.py"],"driver_functions":["coverage_rollback_policy_for_reasons","build_coverage_local_patch_spec","merge_coverage_local_patch_specs","evaluate_coverage_guard"],"backend_functions":["compute_coverage_guard_metrics","build_red_green_receiver","coverage_guard_enlarged_cfg"],"local_patch_state":["coverage_local_patch_level","coverage_local_patch"],"halving_guard_invariant":"spatial coverage rejection selects local_patch_retry while coverage_local_patch_level < max_local_patches; after cap selects coverage_guard_stop_unresolved preserve-for-review; never guard_half_advance for spatial reasons when local_patch enabled","receiver_action_invariant":"local_patch centers are exact guard-offending coordinates; receiver marks elements whose polygon is within radius_mm=4*l0 of centers, refines them red-green to h<=l0/2, and audits max_min_h_at_centers_mm<=h_allowed; test_01 proves actual mesh refinement and element-count change on saved 1431902 failure"},"test_summary":{"new_property_and_saved_snapshot_tests":"7/7 (fail-before confirmed 5/5 pre-fix; tests 06-07 added after code fix and pass)","existing_guard_primary_convergence_epoch_tests":"12/12 passed after local patch (test_consolidated_guard_receiver_v1, test_v2_primary_component_boundary_v1, test_receiver_convergence_preprocessing_v1, test_iteration_cap_resume_epoch_v1)","note":"active acceptance suite unchanged"}}
(BASE/"GUARD_REMEDY_INVARIANT_AUDIT_20261229.json").write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"files":len(files),"source_files":len(source_files),"case2":{k:agg["case2"][k] for k in ("files","accepted","rejected","status_counts","reason_counts","policy_counts","stop_statuses","termination_reasons")},"case3":{k:agg["case3"][k] for k in ("files","accepted","rejected","status_counts","reason_counts","policy_counts","stop_statuses","termination_reasons")},"running":running},indent=2))
