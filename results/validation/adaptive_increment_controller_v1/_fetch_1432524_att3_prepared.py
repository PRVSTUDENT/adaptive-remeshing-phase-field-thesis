import base64,json,re,subprocess
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); G=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; OUT=REPO/"results/validation/adaptive_increment_controller_v1/c3_reduced_1432524_status_images_20261230/evidence"; RD="/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq"
def sh(cmd): return subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",cmd,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(REPO))
def fetch(remote,dest):
 r=sh(f"base64 -w 0 {remote}"); lines=[x.strip() for x in r.stdout.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+",(x.strip() or "!"))]
 if not lines or r.returncode!=0: print("MISS",remote); return False
 d=base64.b64decode(max(lines,key=len)); dest.write_bytes(d); print("OK",dest.name,len(d)); return True
for a in ["cycle03_att02_h0","cycle03_att03_h0"]:
 print("LS",a); print(sh(f"ls -la {RD}/attempts/{a}").stdout[-1200:])
 fetch(f"{RD}/attempts/{a}/prepare_meta.json",OUT/(a+"_prepare_meta.json"))
 fetch(f"{RD}/attempts/{a}/mesh_damage_snapshot.json",OUT/(a+"_snapshot.json"))
print("STA_CURRENT"); print(sh(f"tail -n 4 {RD}/attempts/cycle03_att03_h0/AUTOC3_CYCLE03_ATT03_H0.sta").stdout[-800:])
