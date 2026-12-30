import base64,json,re,subprocess
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); G=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; BASE=REPO/"results/validation/adaptive_increment_controller_v1"; OUT=BASE/"c3_reduced_1432524_status_images_20261230/evidence"; OUT.mkdir(parents=True,exist_ok=True); RD="/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq"; RD2="/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_fresh_r1_lq64_entryq"; O2=BASE/"c3_1432180_status_20261230/evidence"; O2.mkdir(parents=True,exist_ok=True)
def sh(cmd): return subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",cmd,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(REPO))
def fetch(remote,dest):
 r=sh(f"base64 -w 0 {remote}"); lines=[x.strip() for x in r.stdout.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+",(x.strip() or "!"))]
 if not lines or r.returncode!=0: print("MISS",remote); return False
 d=base64.b64decode(max(lines,key=len)); dest.parent.mkdir(parents=True,exist_ok=True); dest.write_bytes(d); print("OK",dest.relative_to(BASE),len(d)); return True
print("UTC",sh("date -u '+%Y-%m-%dT%H:%M:%SZ'").stdout.strip()); print(sh("qstat -u pr21vyci -w").stdout)
for rel,dest in [("checkpoint.json",OUT/"checkpoint.json"),("full_history.json",OUT/"full_history.json"),("cost_accounting.json",OUT/"cost_accounting.json"),("cycle_cost_breakdown.json",OUT/"cycle_cost_breakdown.json"),("config_snapshot.json",OUT/"config_snapshot.json"),("attempts/cycle02_att03_h0/mesh_damage_snapshot.json",OUT/"cycle02_att03_h0_snapshot.json"),("attempts/cycle02_att03_h0/prepare_meta.json",OUT/"cycle02_att03_h0_prepare_meta.json"),("attempts/cycle03_att02_h0/mesh_damage_snapshot.json",OUT/"cycle03_att02_h0_snapshot.json"),("attempts/cycle03_att02_h0/prepare_meta.json",OUT/"cycle03_att02_h0_prepare_meta.json")]: fetch(RD+"/"+rel,dest)
for rel,dest in [("checkpoint.json",O2/"checkpoint.json"),("run_summary.json",O2/"run_summary.json"),("full_history.json",O2/"full_history.json")]: fetch(RD2+"/"+rel,dest)
print("STA_TAIL_2524"); print(sh(f"tail -n 4 {RD}/attempts/cycle03_att02_h0/AUTOC3_CYCLE03_ATT02_H0.sta").stdout[-1200:])
print("STA_TAIL_2180"); print(sh(f"tail -n 4 {RD2}/attempts/cycle08_att01_h0_r4/AUTOC3_CYCLE08_ATT01_H0_R4.sta").stdout[-1200:])
