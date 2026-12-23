import json, hashlib, urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
R=Path(r"D:\Master thesis\autonomous-driver-v1")
COMMIT="38de345763ff8f4795cd56ccf84fd9296df05c51"
HND="HND-AUTODRV-DISC4L0-HARVEST-20261223-001"
TASK="AUTODRV_DISC4L0_HARVEST_20261223"
BASE="https://github.com/PRVSTUDENT/adaptive-remeshing-phase-field-thesis/blob/"+COMMIT+"/"
rep=json.loads((R/"results/validation/adaptive_increment_controller_v1/DISC4L0_V21_HARVEST_20261223.json").read_text())
def sha(p):
 h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest().upper()
images=[]
for cid,e in rep["cases"].items():
    ed=R/e["evidence_dir"]
    for png in sorted((ed/"figures/cycle_mesh_damage").glob("*.png")) if (ed/"figures/cycle_mesh_damage").exists() else []:
        rel=png.relative_to(R).as_posix()
        images.append({"job_id":e["job_id"],"case_id":cid,"case_dir":Path(e["evidence_dir"]).name,"path":rel,
                       "github_blob_url":BASE+rel,"sha256":sha(png),
                       "artifact_kind":"per_cycle_mesh_damage_composite" if "composite" in png.name else "per_cycle_mesh_damage",
                       "mesh_source_revision":f"driver v2.3.0; harvest commit {COMMIT}; evidence {Path(e['evidence_dir']).name}; job {e['job_id']}"})
for name,case in [("case1_disc4l0_mesh.png","C1"),("case2_disc4l0_mesh.png","C2_REPAIRED"),("case3_disc4l0_mesh.png","C3"),("case4_annuli_only_mesh.png","C4")]:
    rel="results/validation/adaptive_increment_controller_v1/disc_donor_approval_20261222/"+name
    png=R/rel
    images.append({"job_id":"donor", "case_id":case,"case_dir":"donor_approval","path":rel,"github_blob_url":BASE+rel,"sha256":sha(png),"artifact_kind":"step0_disc_or_annuli_donor_mesh"})
# verify URLs all resolve
def check(im):
    url=im["github_blob_url"]
    try:
        req=urllib.request.Request(url,method="HEAD",headers={"User-Agent":"Mozilla/5.0"})
        return url,urllib.request.urlopen(req,timeout=30).status
    except Exception as ex:
        return url,str(ex)
with ThreadPoolExecutor(max_workers=8) as ex:
    statuses=list(ex.map(check,images))
bad=[(u,s) for u,s in statuses if s!=200]
if bad:
    print("BAD_URLS",bad[:5]); raise SystemExit(1)
print("verified",len(images),"image URLs HTTP 200")

cases={}
for cid,e in rep["cases"].items():
    cases[cid]={k:e[k] for k in ["job_id","job_name","config","donor_deck","status","termination_reason","accepted_cycles","rejected_cycles","peak_rf2_kN","peak_vs_normal_pct","peak_vs_methodA_pct","peak_5pct_normal_pass","peak_5pct_methodA_pass","final_rf2_kN","final_rf2_pct_of_peak","severance_achieved","d_healing_accepted","h_healing_accepted","snap_exceptions","rejected_cycles_detail","elements_start_accepted","elements_max_accepted","elements_max_all_attempts","cost_rows","cost_total_cycle_sec","cost_solver_sec","per_cycle_figures","snapshots","composite","qstat"]}
cases["C2"]["failure_diagnosis"]=rep["cases"]["C2"]["failure_diagnosis"]
rc={
 "goal_id":"METHOD_C_NORMAL_BASELINE_RESOLUTION_V1","method":"METHOD_C","operation":"method_c_complex_models_sequential",
 "numerical_uncertainty":"Disc4l0 V21 harvest: C1 1431138 COMPLETED_SEVERANCE 21/0 accepted peak 0.75308335 kN (-5.062% vs Normal 0.793233; -4.517% vs MethodA 0.788708; strict Normal 5% FAIL by 0.062pp, MethodA 5% PASS), terminal 0.00387053 kN=0.514% peak, healing0/0, 1 snap c21 -6.2115% disclosed, elements 4040->15051, cost 7964.269 s; C2 1431139 FAILED_COARSE_DONOR 0/0 cycles, donor rejected 1, 5468 elems, cost 266.802 s, one constrained sliver repair fix (bad tris <10deg 40->0, h limits preserved) and R1 1431205 running; C3 1431140 STOPPED_PHYSICAL_SNAP_EVENT 4/1 cycles peak 4.0531747 kN (-21.065% Normal; -14.195% MethodA, FAIL both), terminal c4 80.6622% peak not severed, healing0/0 snaps0, elems5882->9890 (rejected c5 13916), cost4686.906 s incl rejected; C4 1431141 STOPPED_PHYSICAL_SNAP_EVENT 5/1 cycles peak0.72496766 kN (-2.111% Normal; -0.016% MethodA PASS both), terminal c5 90.2578% peak not severed, healing0/0 snaps0, elems11970->14901 (rejected c6 15680), cost9757.957 s incl rejected. No wider refinement/band change without owner approval.",
 "expected_numerical_result":"Independent Muse/owner review of disc4l0 V21 harvest + C2 quality-repair diagnosis and R1 authorization; confirm honest C1 peak Normal-5% fail (.062pp) while severed at 0.514% peak with disclosed c21 snap; evaluate C3 peak FAIL and C3/C4 STOPPED_PHYSICAL_SNAP_EVENT needing owner direction; monitor C2 R1 1431205; Master OPEN; no C4/C3/C1 wider refinement without explicit owner approval.",
 "indicator_type":"METHOD_C_COMBINED_DRIVER","indicator_role":"METHOD_C_DRIVER","causal_evidence_status":"MISSING"}
payload={
 "protocol":"INDEPENDENT_STRUCTURED_REVIEW_V1","correlation_id":HND,"task_id":TASK,
 "title":"23 Dec 2026 disc4l0 V21 harvest: C1 severed 0.514% peak (Normal-5.062% honest FAIL, MethodA PASS, 1 c21 snap); C2 failed donor 0 cycles -> sliver repair R1 1431205 running; C3 peak FAIL 14.2% MethodA stopped snap; C4 peak PASS 2.1% Normal stopped snap; Master OPEN",
 "branch":"exp/autonomous-driver-v1","commit_sha":COMMIT,
 "model_used":"Command Code coordinator; free-explorer (stealth/crux-alpha:free) read-only mapped harvest tooling/layout; free-auditor (stealth/glyph-cluster:free) previous-turn partial config/hash audit; coordinator performed guarded harvest, metrics arithmetic, composites, C2 diagnosis/repair verification.",
 "cases":cases,"image_manifest":images,
 "report_artifacts":{
   "harvest_json":"results/validation/adaptive_increment_controller_v1/DISC4L0_V21_HARVEST_20261223.json",
   "harvest_md":"results/validation/adaptive_increment_controller_v1/DISC4L0_V21_HARVEST_20261223.md",
   "c2_r1_build":"results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R1_PACKAGE_BUILD_20261223.json",
   "github_blob_urls":{n:BASE+n for n in ["results/validation/adaptive_increment_controller_v1/DISC4L0_V21_HARVEST_20261223.json","results/validation/adaptive_increment_controller_v1/DISC4L0_V21_HARVEST_20261223.md","results/validation/adaptive_increment_controller_v1/C2_V21DISC4L0_R1_PACKAGE_BUILD_20261223.json"]}},
 "governance_status":{"master_goal_status":"OPEN","tolerances_unchanged":"hold gate +/-5% RF2 with opt-in snap exception; healing==0; severance RF2<=5% peak; peak 5% Normal PASS and MethodA comparison reported; no band/wider refinement without owner approval.",
   "active_jobs":{"1431205":"C2 V21DISC4L0_R1 R mediumq 64GB/36h; quality-repaired donor; submitted 2026-12-23T04:01:57Z after 1431139 consumed"},
   "c2_one_fix":"Constrained Laplacian sliver repair on C2 donor: fixed boundaries/slit/hole; positive Jacobians; h<=l0/2 preserved; bad tris <10deg 40->0; bad <15deg 91->5; 123 nodes moved max 0.012973 mm; disc max sqrt-area h/l0=0.454047 max-edge=0.483385; annulus max=0.44573; 1/1 hole untouched; same frozen V21 driver/UEL; new job/contract/run_dir R1; no duplicate; 1431139 consumed.",
   "next_needs":"Monitor/harvest C2 R1 1431205; owner direction for C3/C4 stopped snap events and C1 peak strict Normal 5% miss (do not widen refinement/band without approval); master OPEN."},
 "research_contract":rc,
 "requested_review":{
  "decision_type_B_scientific_acceptance":"Inspect harvest report, full_history, per-cycle snapshots/composites at commit-pinned links; confirm numbers and honest C1 peak statement; assess C2 donor failure and one-fix quality repair/R1.",
  "decision_type_C_overall_goal":"Master OPEN until all four severed same frozen V21; direct next_instruction and top-level next_operation; do not authorize wider refinement/band changes automatically.",
  "question":["Confirm C1 COMPLETED_SEVERANCE 0.514% peak with c21 snap exception and Normal -5.062% FAIL vs MethodA -4.517% PASS honestly reported.","Confirm C2 1431139 failure diagnosis (40 distorted slivers; inc104 too many attempts) and quality-repair R1 1431205.","Direct concrete action for C3 peak FAIL and C3/C4 stopped snap events without wider refinement/band change."]
 }
}
out=R/"project_coordination/bridge_thesis_review"/(HND+".request-draft.txt")
out.write_text("[BRIDGE_HANDOFF_ID="+HND+"]\nINDEPENDENT_STRUCTURED_REVIEW_V1\n"+json.dumps(payload,indent=2)+"\n",encoding="utf-8",newline="\n")
print(out, out.stat().st_size, "images",len(images))
