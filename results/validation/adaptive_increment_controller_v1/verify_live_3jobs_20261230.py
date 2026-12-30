import base64,json,re,subprocess
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); G=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; OUT=REPO/"results/validation/adaptive_increment_controller_v1"; RUNS={"1432179":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq","1432180":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_fresh_r1_lq64_entryq","1432481":"/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_reduced_fresh_r2_lq64_entryq"}
def sh(cmd): return subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",cmd,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(REPO))
def remote_py(code):
 b=base64.b64encode(code.encode()).decode(); cmd=f'python3 -c "import base64;exec(base64.b64decode(\'{b}\'))"'; r=sh(cmd); lines=[x for x in r.stdout.splitlines() if x.startswith("{")]; 
 if not lines: return {"_stdout":r.stdout[-500:],"_stderr":r.stderr[-500:],"_rc":r.returncode}
 return json.loads(lines[-1])
out={"schema":"LIVE_STATUS_VERIFICATION_3JOBS_V1","date":"2026-12-30","remote_utc":sh("date -u '+%Y-%m-%dT%H:%M:%SZ'").stdout.strip(),"qstat":sh("qstat -u pr21vyci -w").stdout,"jobs":{}}
for jid,rd in RUNS.items():
 code="""
import json,os,glob
rd=%r
cp=json.load(open(rd+'/checkpoint.json'))
hist=json.load(open(rd+'/full_history.json'))['rows']
acc=[r for r in hist if r.get('kind')=='CYCLE_ATTEMPT' and r.get('accepted')]
rej=[r for r in hist if r.get('kind')=='CYCLE_ATTEMPT' and not r.get('accepted')]
def slim(r):
 ks=['cycle','attempt_id','attempt_index','halving_level','coverage_enlarge_level','coverage_local_patch_level','accepted','status','solver_status','exit_status','elems','n_nodes','u2_end_mm','rf2_end_kN','peak_rf2_kN','max_d_end','d_healing_count','h_healing_count','snap_exception','rf2_hold_end_jump_pct','primary_tip_x_mm','primary_tip_y_mm','tip_max_x_mm','path_ahead_mm','secondary_damage_component_count','crack_exit_top_edge','severance_reached','solver_wall_sec','preprocessing_wall_sec','failure_phase','failure_reason','coverage_guard_reasons','coverage_rollback_policy']
 return {k:r.get(k) for k in ks if k in r}
acts=sorted(glob.glob(rd+'/attempts/*'))
prep={}
for p in reversed(acts):
 pm=os.path.join(p,'prepare_meta.json')
 if os.path.exists(pm):
  d=json.load(open(pm)); ref=d.get('refinement') or {}; lp=ref.get('local_patch') or ref.get('local_patch_audit') or {}; red=ref.get('reduced_refinement') or {}
  prep={'attempt_dir':os.path.basename(p),'mtime':os.path.getmtime(pm),'receiver_elems':((d.get('receiver') or {}).get('nphys') or (d.get('receiver') or {}).get('elems') or (d.get('receiver_mesh') or {}).get('nphys')),'strategy':ref.get('strategy'),'guard_enabled':(ref.get('donor_h_guard') or {}).get('enabled'),'guard_after':{k:(ref.get('donor_h_guard') or {}).get('after',{}).get(k) for k in ['passed','h_max_mm','max_allowed_h_mm','frac_h_le_l0_half','band_elem_count']},'local_patch':{k:lp.get(k) for k in ['enabled','patch_level','centers_count','covered_centers','radius_mm','max_min_h_at_centers_mm','refined_h_ok','pending_elems_final']},'reduced_enabled':red.get('enabled'),'reduced_zone_elem_counts':red.get('zone_elem_counts'),'reduced_separate_hotspot_components':red.get('separate_hotspot_components'),'reduced_wake_coarsening_enabled':red.get('wake_coarsening_enabled'),'reduced_guard_after':{k:(red.get('guard_after') or {}).get(k) for k in ['passed','h_max_mm','violating_elems','max_h_over_target_ratio','target_elem_count']},'reduced_iterations_used':red.get('iterations_used')}
  break
inprog=cp.get('in_progress') or {}; aid=inprog.get('attempt_id') or ''; ad=rd+'/attempts/'+aid; files={}
for nm in ['.sta','.msg','.lck','.odb']:
 fs=glob.glob(os.path.join(ad,'AUTOC*'+nm))
 if fs: files[nm]={'size':os.path.getsize(fs[0]),'mtime':os.path.getmtime(fs[0])}
statail=''
sts=glob.glob(os.path.join(ad,'*.sta'))
if sts:
 try: statail='\n'.join(open(sts[0],errors='ignore').read().splitlines()[-4:])
 except: pass
print(json.dumps({'checkpoint':{k:cp.get(k) for k in ['status','phase','termination_reason','config_sha256','saved_at_utc','accepted_cycles','current_cycle','attempt_index','halving_level','coverage_enlarge_level','coverage_local_patch_level','rejected_streak_in_cycle','resume_epoch','peak_rf2_kN','current_advance_mm','in_progress','coverage_local_patch']},'history_count':len(hist),'last_accepted':slim(acc[-1]) if acc else None,'last_rejected':slim(rej[-1]) if rej else None,'recent_attempt_rows':[slim(r) for r in hist[-7:] if r.get('kind')=='CYCLE_ATTEMPT'],'latest_prepare':prep,'in_progress_dir':ad,'in_progress_files':files,'sta_tail':statail}))
""" % rd
 out["jobs"][jid]=remote_py(code)
(OUT/"LIVE_STATUS_VERIFICATION_3JOBS_20261230.json").write_text(json.dumps(out,indent=2)+"\n",encoding="utf-8")
for j in ("1432179","1432180","1432481"):
 d=out["jobs"][j]; cp=d.get("checkpoint",{}); a=d.get("last_accepted",{}); r=d.get("last_rejected",{}); lp=d.get("latest_prepare",{}); print("==",j,"cp",{k:cp.get(k) for k in ["status","phase","accepted_cycles","current_cycle","attempt_index","halving_level","coverage_enlarge_level","coverage_local_patch_level","rejected_streak_in_cycle","saved_at_utc","peak_rf2_kN"]},"acc",{k:a.get(k) for k in ["cycle","attempt_id","status","elems","u2_end_mm","rf2_end_kN","max_d_end","d_healing_count","h_healing_count","snap_exception","secondary_damage_component_count","path_ahead_mm"]},"rej",{k:r.get(k) for k in ["cycle","attempt_id","status","elems","u2_end_mm","rf2_end_kN","coverage_guard_reasons","failure_phase","failure_reason"]},"files",d.get("in_progress_files"),"sta",(d.get("sta_tail") or "")[-180:],"prep_attempt",lp.get("attempt_dir"),"reduced",lp.get("reduced_zone_elem_counts"),"lp",lp.get("local_patch"))
