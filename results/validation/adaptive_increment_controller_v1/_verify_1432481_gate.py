import base64,json,re,subprocess
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); G=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; OUT=REPO/"results/validation/adaptive_increment_controller_v1/live_verify_1432481_gate_20261230"; OUT.mkdir(parents=True,exist_ok=True); RD="/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_reduced_fresh_r2_lq64_entryq"
def sh(cmd): return subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",cmd,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(REPO))
def fetch(remote,dest):
 r=sh(f"base64 -w 0 {remote}"); lines=[x.strip() for x in r.stdout.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+",(x.strip() or "!"))]
 if not lines or r.returncode!=0: print("MISS",remote); return None
 d=base64.b64decode(max(lines,key=len)); dest.write_bytes(d); print("OK",dest.name,len(d)); return d
fetch(RD+"/checkpoint.json",OUT/"checkpoint.json"); fetch(RD+"/full_history.json",OUT/"full_history.json"); fetch(RD+"/cycle_cost_breakdown.json",OUT/"cycle_cost_breakdown.json"); fetch(RD+"/attempts/cycle06_att04_h0/prepare_meta.json",OUT/"prepare_meta_cycle06_att04_h0.json")
print("UTC",sh("date -u '+%Y-%m-%dT%H:%M:%SZ'").stdout.strip()); print("QSTAT",sh("qstat -u pr21vyci -w").stdout)
cp=json.loads((OUT/"checkpoint.json").read_text()); h=json.loads((OUT/"full_history.json").read_text())["rows"]; cyc=[r for r in h if r.get("kind")=="CYCLE_ATTEMPT"]
print("CP",{k:cp.get(k) for k in ["status","phase","accepted_cycles","current_cycle","attempt_index","rejected_streak_in_cycle","peak_rf2_kN","saved_at_utc"]},cp.get("in_progress"))
for r in cyc[-5:]:
 print("ROW",{k:r.get(k) for k in ["cycle","attempt_id","accepted","status","elems","u2_end_mm","rf2_end_kN","rf2_pct_of_peak","primary_tip_x_mm","primary_tip_y_mm","tip_max_x_mm","path_ahead_mm","secondary_damage_component_count","coverage_guard_reasons","coverage_rollback_policy","d_healing_count","h_healing_count"]})
p=json.loads((OUT/"prepare_meta_cycle06_att04_h0.json").read_text()); red=(p.get("refinement") or {}).get("reduced_refinement") or {}; lp=(p.get("refinement") or {}).get("local_patch") or {}; print("ATT4",{"elems":(p.get("receiver") or {}).get("elems"),"zone":red.get("zone_elem_counts"),"guard":{k:(red.get("guard_after") or {}).get(k) for k in ["passed","h_max_mm","violating_elems","target_elem_count"]},"lp":{k:lp.get(k) for k in ["patch_level","centers_count","covered_centers","refined_h_ok","pending_elems_final","max_min_h_at_centers_mm"]},"components":red.get("separate_hotspot_components"),"wake_coarsening":red.get("wake_coarsening_enabled")})
