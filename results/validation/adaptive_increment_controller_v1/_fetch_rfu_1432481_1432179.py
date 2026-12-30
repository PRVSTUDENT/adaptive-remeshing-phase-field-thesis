import base64,json,re,subprocess
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); G=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; BASE=REPO/"results/validation/adaptive_increment_controller_v1"
JOBS=[("c2_1432481",BASE/"live_verify_3jobs_1800_20261230/full_history.json","/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_reduced_fresh_r2_lq64_entryq","c2_reduced_1432481_rfu_overlay_20261230/evidence"),("c3_1432179",BASE/"live_verify_3jobs_1810_20261230/full_history.json","/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_disc6l0_peakb_mediumq64_entryq","c3_lpc_1432179_rfu_overlay_20261230/evidence")]
def sh(cmd): return subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",cmd,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(REPO))
def fetch(remote,dest):
 r=sh(f"base64 -w 0 {remote}"); lines=[x.strip() for x in r.stdout.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+",(x.strip() or "!"))]
 if not lines or r.returncode!=0: print("MISS",remote,r.returncode); return False
 d=base64.b64decode(max(lines,key=len)); dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(d); return True
for tag,histp,rd,tagdir in JOBS:
 out=BASE/tagdir; out.mkdir(parents=True,exist_ok=True); (out/"full_history.json").write_bytes(histp.read_bytes()); h=json.loads(histp.read_text())["rows"]; acc=[r for r in h if r.get("kind")=="CYCLE_ATTEMPT" and r.get("accepted")]; ok=0
 for fn,dest in [("donor/coarse_donor/odb_extract.json.gz",out/"donor/odb_extract.json.gz"),("cycle_cost_breakdown.json",out/"cycle_cost_breakdown.json"),("cycle_cost_breakdown.csv",out/"cycle_cost_breakdown.csv"),("config_snapshot.json",out/"config_snapshot.json"),("checkpoint.json",out/"checkpoint.json"),("run_summary.json",out/"run_summary.json")]:
  if fetch(rd+"/"+fn,dest): ok+=1
 for r in acc:
  aid=r["attempt_id"]; dest=out/"attempts"/aid/"rf_u_increments.csv"
  if fetch(rd+"/attempts/"+aid+"/rf_u_increments.csv",dest): ok+=1
 print("FETCHED",tag,"accepted",len(acc),"okfiles",ok)
