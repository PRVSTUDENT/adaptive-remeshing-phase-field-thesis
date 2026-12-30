import base64,json,re,subprocess
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); G=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; OUT=REPO/"results/validation/adaptive_increment_controller_v1/c2_predictive_1432534_status_20261230"; OUT.mkdir(parents=True,exist_ok=True); RD="/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_predictive_r1_lq64_entryq"
def sh(cmd): return subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",cmd,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(REPO))
def fetch(remote,dest):
 r=sh(f"base64 -w 0 {remote}"); lines=[x.strip() for x in r.stdout.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+",(x.strip() or "!"))]
 if not lines or r.returncode!=0: print("MISS",remote); return False
 d=base64.b64decode(max(lines,key=len)); dest.write_bytes(d); print("OK",dest.name,len(d)); return True
print("UTC",sh("date -u '+%Y-%m-%dT%H:%M:%SZ'").stdout.strip()); print(sh("qstat -u pr21vyci -w").stdout)
for fn in ["checkpoint.json","driver.log.jsonl","config_snapshot.json"]: fetch(RD+"/"+fn,OUT/fn)
cp=json.loads((OUT/"checkpoint.json").read_text()); print("CP",{k:cp.get(k) for k in ["status","phase","config_sha256","accepted_cycles","current_cycle","attempt_index","saved_at_utc","peak_rf2_kN","termination_reason"]},cp.get("in_progress"))
print("LOG"); print(sh(f"tail -n 4 {RD}/driver.log.jsonl").stdout[-1500:])
