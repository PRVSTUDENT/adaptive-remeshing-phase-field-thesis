import json,hashlib,sys
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); B=REPO/"results/validation/adaptive_increment_controller_v1"; sys.path.insert(0,str(B)); import autonomous_driver_v1 as drv
sha=lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()
C2=json.loads((B/"autonomous_driver_configs/case2_consolidated_v2_d030_predictive_v4_2_stepfix_cont_c4.json").read_text()); C3=json.loads((B/"autonomous_driver_configs/case3_consolidated_v2_d030_reduced_fresh_v4_2_stepfix_cont_c1.json").read_text())
h3=json.loads((B/"preserve_1432640_c1_20270101/full_history.json").read_text())["rows"]
# same prefix helper used by test
def c3_hist():
 out=[]
 for r in h3:
  if r.get("kind")=="COARSE_DONOR": out.append(r)
  elif r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)==1: out.append(r)
  if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted") is True and int(r.get("cycle") or 0)==1: break
 return out
h2=json.loads((B/"harvest_1432649_final_20270101/full_history.json").read_text())["rows"]; h2=[r for r in h2 if r.get("kind")=="COARSE_DONOR" or (r.get("kind")=="CYCLE_ATTEMPT" and int(r.get("cycle") or 0)<=4)]
v3=drv.resolve_attempt_adaptive_advance(C3,c3_hist(),float(C3["cycle"]["u2_advance_mm"]),halving_level=0); v2=drv.resolve_attempt_adaptive_advance(C2,h2,float(C2["cycle"]["u2_advance_mm"]),halving_level=0)
rep={"schema":"GENERALISED_V4_2_RESUME_ADVANCE_FIX_VALIDATION_20270101_V1","date":"2027-01-01","source_sha256":{"autonomous_driver_v1.py":sha(B/"autonomous_driver_v1.py"),"test":sha(B/"tests/test_generalised_v4_2_resume_advance_20270101.py")},"fix":"resolve_attempt_adaptive_advance applies predictive_context adaptive advance before _run_cycle_attempt constructs request and in explicit checkpoint resume; halving_level>0 preserves gate rollback; accepted-cycle transition unchanged","reproduced":{"case3_nominal":0.0125,"case3_resolved_fine":v3,"case2_nominal":0.0006,"case2_resolved_fine":v2},"regression":{"all_tests":["tests/test_generalised_v4_2_resume_advance_20270101.py","tests/test_generalised_v4_2_coverage_remedy_20270101.py","tests/test_generalised_v4_2_stepping_cost_20270101.py","tests/test_generalised_v4_2_wedge_budget_20270101.py","tests/test_generalised_v4_2_regression_bridge_20270101.py","tests/test_generalised_v4_1_fixes_20261231.py","tests/test_generalised_v4_stepping_20261231.py","tests/test_predictive_v4_20261231.py","tests/test_documented_snap_case3_stop_chains_v1.py","tests/test_documented_snap_accept.py"],"result":"57 passed","static":{"pyflakes_output_lines":0,"compileall":"clean"},"accepted_cycle_transition_unchanged":True,"gate_rollback_preserved":True},"live_jobs_note":"Fix committed offline only; no packages rebuilt/changed, no live 1432656/1432659 intervention, no new submission. Review required before using fix in any future submission.","hnd094_transport":"BRIDGE_RESPONSE_INVALID_TRANSPORT_JSON; bridge_response.ready preserved as request-echo UTF-16 file; user-delivered review content APPROVE/CONTINUE not treated as signed transport approval; safe monitoring+offline fix followed."}
p=B/"GENERALISED_V4_2_RESUME_ADVANCE_FIX_VALIDATION_20270101.json"; p.write_text(json.dumps(rep,indent=2)+"\n",encoding="utf-8"); print("WROTE",p,"C3",v3,"C2",v2)
