import json, hashlib, csv
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1")
EV=REPO/"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence"
COMMIT="6760603d133315869f3ac2381ed74a9e5823106f"
HND="HND-AUTODRV-HARVEST-20261222-001"
TASK="AUTODRV_HARVEST_PEAK_FORCE_20261222"
BASE_URL="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/"+COMMIT+"/"

def sha(p):
    h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()

def load(d):
    p=EV/d
    rs=json.loads((p/"run_summary.json").read_text()) if (p/"run_summary.json").exists() else {}
    qa=json.loads((p/"harvest_audit.json").read_text()) if (p/"harvest_audit.json").exists() else {}
    return p,rs,qa

jobs={}
specs=[
 ("1431015","case1_real_v21rfdb","C1 V21RFDB broad","case1_v15.json","P0_case1_singlejob_v21rfdb_broad_entryq","PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB","PK_C1_BROAD_RFD_D0.inp"),
 ("1431099","case1_real_v21rfdb_r1","C1 V21RFDB_R1 continuous resume","case1_v15.json","P0_case1_singlejob_v21rfdb_r1_broad_entryq","PK_AUTODRV_C1_SINGLEJOB_EQ_V21RFDB_R1","PK_C1_BROAD_RFD_D0.inp"),
 ("1431017","case2_real_v21rfdb","C2 V21RFDB broad","case2_v8.json","P1_case2_singlejob_v21rfdb_broad_entryq","PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB","PK_C2_BROAD_RFD_D0.inp"),
 ("1431050","case2_real_v21rfdb_r1","C2 V21RFDB_R1","case2_v8.json","P1_case2_singlejob_v21rfdb_r1_broad_entryq","PK_AUTODRV_C2_SINGLEJOB_EQ_V21RFDB_R1","PK_C2_BROAD_RFD_D0.inp"),
 ("1431023","case3_real_v21rfd2","C3 V21RFD2 local/path refined","case3_v7.json","P3_case3_singlejob_v21rfd2_mediumq64_entryq","PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD2_MQ64","PK_C3_PA_D0RFD_H05.inp"),
 ("1431065","case3_real_v21rfd3","C3 V21RFD3 broad donor","case3_v8.json","P3_case3_singlejob_v21rfd3_mediumq64_entryq","PK_AUTODRV_C3_SINGLEJOB_EQ_V21RFD3_MQ64","PK_C3_BROAD_RFD_D0.inp"),
 ("1431019","case4_real_v21rfd","C4 V21RFD refined","case4_v14.json","P2_case4_singlejob_v21rfd_pathahead_entryq","PK_AUTODRV_C4_SINGLEJOB_EQ_V21RFD","PK_C4_PA_D0_HOLES2L0.inp"),
]
for jid,d,cver,cfg,pkg,job,deck in specs:
    p,rs,qa=load(d)
    cr=list(csv.DictReader((p/"cycle_cost_breakdown.csv").open())) if (p/"cycle_cost_breakdown.csv").exists() else []
    fh=json.loads((p/"full_history.json").read_text()).get("rows",[]) if (p/"full_history.json").exists() else []
    cyc=[r for r in fh if r.get("kind")=="CYCLE_ATTEMPT"]
    snaps=[{"cycle":r.get("cycle"),"attempt_id":r.get("attempt_id"),"reasons":r.get("snap_exception_reasons")} for r in cyc if r.get("snap_exception_applied")]
    entry={
      "case_version":cver,"config":cfg,"package":f"models/pandey_kumar_mode1/336_autonomous_driver_v1/{pkg}","job_name":job,
      "donor_deck":"models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/"+("P3_case3_broad_refined_donor_v21/" if cver.startswith("C3 V21RFD3") else "P3_case3_refined_donor_v21/" if d=="case3_real_v21rfd2" else "P2_case4_refined_donor_v21/" if d=="case4_real_v21rfd" else "P0_case1_broad_refined_donor_v21/" if d.startswith("case1") else "P1_case2_broad_refined_donor_v21/")+deck,
      "qstat":qa.get("qstat"),"status":rs.get("status"),"termination_reason":rs.get("termination_reason"),
      "accepted_cycles":rs.get("accepted_cycles"),"rejected_attempts_count":rs.get("rejected_attempts_count"),
      "peak_rf2_kN":rs.get("peak_rf2_kN"),"final_rf2_kN":rs.get("final_rf2_kN"),"final_rf2_pct_of_peak":rs.get("final_rf2_pct_of_peak"),
      "severance_achieved":rs.get("severance_achieved"),
      "d_healing_accepted":sum(float(r.get("d_healing_count") or 0) for r in cyc),
      "h_healing_accepted":sum(float(r.get("h_healing_count") or 0) for r in cyc if r.get("accepted") is True),
      "snap_exceptions":snaps,
      "max_elems":max((int(float(r.get("elems") or 0)) for r in cyc if r.get("accepted") is True),default=None),
      "cost_rows":len(cr),
      "cost_total_cycle_sec":round(sum(float(r.get("total_cycle_sec") or 0) for r in cr),3),
      "cost_solver_sec":round(sum(float(r.get("abaqus_solve_sec") or 0) for r in cr),3),
      "rejected_rows":[{"cycle":r.get("cycle"),"attempt_id":r.get("attempt_id"),"status":r.get("rejection_reason") or r.get("rejection_reasons")} for r in cr if str(r.get("accepted")).lower()!="true"],
      "evidence_dir":f"results/validation/adaptive_increment_controller_v1/autonomous_driver_v1_evidence/{d}",
      "evidence_hashes":{fn:sha(p/fn) for fn in ["run_summary.json","full_history.csv","cycle_cost_breakdown.csv","qstat_xf_"+jid+".mmaster02.txt"] if (p/fn).exists()},
      "driver_log_hashes":{fn:sha(p/fn) for fn in ["driver.log.jsonl","harvest_audit.json"] if (p/fn).exists()},
    }
    if cyc:
        entry["last_cycle_row"]={k:cyc[-1].get(k) for k in ["cycle","attempt_id","status","elems","rf2_end_kN","rf2_pct_of_peak","rf2_hold_end_jump_pct","snap_exception_applied","d_healing_count","h_healing_count"]}
    jobs[jid]=entry

img_dirs=[
 ("1431015","CASE1","case1_real_v21rfdb"),
 ("1431099","CASE1","case1_real_v21rfdb_r1"),
 ("1431017","CASE2","case2_real_v21rfdb"),
 ("1431050","CASE2","case2_real_v21rfdb_r1"),
 ("1431023","CASE3","case3_real_v21rfd2"),
 ("1431065","CASE3","case3_real_v21rfd3"),
 ("1431019","CASE4","case4_real_v21rfd"),
 ("1430822","CASE4","case4_real_v21"),
]
images=[]
for jid,case,dirn in img_dirs:
    d=EV/dirn/"figures/cycle_mesh_damage"
    if not d.exists(): continue
    for png in sorted(d.glob("*.png")):
        rel=png.relative_to(REPO).as_posix()
        images.append({
          "job_id":jid,"case_id":case,"case_dir":dirn,
          "path":rel,"github_blob_url":BASE_URL+rel,
          "sha256":sha(png),
          "artifact_kind":"per_cycle_mesh_damage_composite" if "composite" in png.name else "per_cycle_mesh_damage",
          "mesh_source_revision":f"driver v2.3.0; commit {COMMIT}; evidence {dirn}; job {jid}",
        })

rc={
 "goal_id":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","method":"METHOD_C",
 "operation":"method_c_complex_models_sequential",
 "numerical_uncertainty":"C1 V21RFDB broad-band refined donor continuous 1431015+1431099 COMPLETED_SEVERANCE: peak 0.75365486 kN (-4.989% vs Normal 0.793233; -4.444% vs Method A 0.788708), terminal 0.0046252395 kN=0.6137% peak, 21 accepted 0 rejected, healing 0/0, snap exception c21 disclosed; C2 V21RFDB_R2 1431113 currently R at 5 accepted cycles peak 0.5457055 kN (+0.182% vs Normal 0.544716; -8.738% vs Method A 0.597955), not severed yet; C4 V21RFD_R1 1431120 queued after 1431019 donor timeout at 4h (peak donor preflight 0.73856146 kN=-0.275% vs Normal 0.740600; +1.859% vs Method A 0.725083), refined severance unfinished; C3 V21RFD4 1431112 R at 2 accepted cycles peak 4.0421269 kN (-14.429% vs Method A 4.7237; -21.280% vs Normal 5.134822) FAILS peak-force target, not severed; finished jobs 1431017/1431050/1431023/1431065/1431019 harvested with evidence. All values from evidence/remote logs, no guessing from qstat disappearance.",
 "expected_numerical_result":"Independent Muse review of peak-force answer and finished-job harvest; confirm C1 severance at 0.6137% peak with disclosed c21 snap exception; direct priority action for C3 peak-force failure (-14.43% vs Method A 4.7237) and continued C2/C4 refined severance; Master OPEN.",
 "indicator_type":"METHOD_C_COMBINED_DRIVER","indicator_role":"METHOD_C_DRIVER","causal_evidence_status":"MISSING"
}
payload={
 "protocol":"INDEPENDENT_STRUCTURED_REVIEW_V1","correlation_id":HND,"task_id":TASK,
 "title":"22 Dec 2026 harvest/peak-force report: C1 severance 0.6137% peak PASS; C2 peak +0.18% Normal (unfinished); C4 donor preflight -0.28% Normal (unfinished); C3 FAIL -14.43% vs Method A 4.7237",
 "goal_id":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","branch":"exp/autonomous-driver-v1","commit_sha":COMMIT,
 "model_used":"Command Code coordinator; free-auditor (stealth/glyph-cluster:free) independently audited finished-job metrics, peak-force arithmetic, image manifest, C1 continuous severance, and C2/C3/C4 package registration; free-explorer (stealth/crux-alpha:free) attempted bridge/publisher and C2 geometry investigation but errored with no output; free-worker (reflection/beam-contributor:free) attempt earlier failed due no execution tool; coordinator generated/verified C4 coarse composite and final numbers from files/receipts.",
 "research_contract":rc,
 "governance_status":{
   "model_used":"Command Code coordinator; free-auditor stealth/glyph-cluster:free; free-explorer stealth/crux-alpha:free (failed/no output); free-worker reflection/beam-contributor:free (failed no exec)",
   "master_goal_status":"OPEN","tolerances_unchanged":"hold gate +/-5% RF2 with documented opt-in snap exception; healing==0; severance RF2<=5% peak; max 3 halvings",
   "peak_force_answer":{
      "C1":{"verdict":"PASS","peak_kN":0.75365486,"vs_normal_pct":-4.989,"vs_methodA_pct":-4.444,"coarse_peak_kN":0.887533,"coarse_vs_normal_pct":11.888,"terminal_pct_peak":0.6137,"severed":True},
      "C2":{"verdict":"PEAK_PASS_SEVERANCE_UNFINISHED","peak_kN":0.5457055,"vs_normal_pct":0.182,"vs_methodA_pct":-8.738,"coarse_peak_kN":0.64017208,"coarse_vs_normal_pct":17.524,"accepted_cycles_last":5,"running_job":"1431113"},
      "C4":{"verdict":"DONOR_PREFLIGHT_PASS_SEVERANCE_UNFINISHED","refined_donor_peak_kN":0.73856146,"vs_normal_pct":-0.275,"vs_methodA_pct":1.859,"coarse_peak_kN":0.74828066,"coarse_vs_normal_pct":1.037,"refined_job":"1431120 queued (1431019 donor timeout at 4h)","refined_terminal":False},
      "C3":{"verdict":"FAIL_PEAK_DISCREPANCY_UNFINISHED","current_peak_kN":4.0421269,"vs_normal_pct":-21.280,"vs_methodA_4p7237_pct":-14.429,"prior_refined_peak_kN":4.0194412,"prior_vs_methodA_pct":-14.909,"prior_v7_peak_kN":4.3803378,"v7_vs_methodA_pct":-7.269,"accepted_cycles_last":2,"running_job":"1431112","broad_refined_donor_cleared_peak":False}
   },
   "active_jobs":"1431112 C3 V21RFD4 R (2 accepted, cycle3 running, peak 4.0421269); 1431113 C2 V21RFDB_R2 R (5 accepted at last log, cycle6 running, peak 0.5457055); 1431120 C4 V21RFD_R1 Q (timeout raised to 8h); no duplicates; no new submissions during harvest handoff window.",
   "next_operations_needed":"C3 critical path: diagnose/fix peak-force deficit (-14.43% vs Method A 4.7237) and continue C3 runs mediumq/longq; monitor C2 1431113 and C4 1431120; deadline all 4 severed same frozen v2.3.0/V21 by end 23 Dec."
 },
 "finished_jobs":jobs,
 "running_jobs":{
   "1431112":{"case":"C3","version":"V21RFD4 broad damage/tip-derived donor (13,655 el)","state":"R mediumq","accepted_cycles_last":2,"peak_rf2_kN":4.0421269,"last_progress":"cycle3 started 14:26Z; no terminal; 0 healing/0 snaps/3 holes untouched in accepted cycles"},
   "1431113":{"case":"C2","version":"V21RFDB_R2 broad donor + red_green_current receiver","state":"R mediumq","accepted_cycles_last":5,"peak_rf2_kN":0.5457055,"last_progress":"cycle6 started 14:29Z; cycle5 accepted 88.8438% peak, elems 15435, holes untouched true, healing 0; no terminal"},
   "1431120":{"case":"C4","version":"V21RFD_R1 refined donor, per-attempt timeout 8h","state":"Q mediumq","accepted_cycles":0,"note":"queued behind 1431112/1431113; timeout fix only"}
 },
 "peak_force_answer_conclusion":"Broad-band refined donor clears peak discrepancy for C1 (-4.989% vs Normal; severed 0.6137% peak) and C2 (+0.182% vs Normal; severance unfinished); C4 donor preflight -0.275% vs Normal (refined run unfinished); C3 FAILS: 4.0421269 kN is -14.429% vs Method A 4.7237 (-21.280% vs Normal 5.134822), so broad refined donor did NOT clear C3 peak discrepancy.",
 "image_manifest":images,
 "requested_review":{
   "decision_type_B_scientific_acceptance":"Inspect finished-job evidence and images; confirm C1 continuous 1431015+1431099 severance (0.6137% peak, c21 snap exception) and evaluate the peak-force PASS/FAIL/UNFINISHED table.",
   "decision_type_C_overall_goal":"Master OPEN until all four cases severed on same frozen v2.3.0/V21 + broad-band refined donor and Muse confirms each; direct concrete next action for C3 peak-force failure and C2/C4 unfinished runs.",
   "question":["Confirm C1 severance evidence and c21 snap exception disclosure.","Is the broad-band refined donor peak-force conclusion correct for C1/C2/C4, and what exact corrective action is directed for C3 peak deficit vs Method A 4.7237?","Provide next_instruction_to_antigravity and top-level next_operation research_contract while Master OPEN."]
 }
}
txt="INDEPENDENT_STRUCTURED_REVIEW_V1\n"+json.dumps(payload,indent=2,sort_keys=True)+"\n"
out=REPO/"project_coordination/bridge_thesis_review"/(HND+".request-draft.txt")
out.write_text(txt,encoding="utf-8")
print(out, "chars", len(txt), "images", len(images), "finished_jobs", len(jobs))
