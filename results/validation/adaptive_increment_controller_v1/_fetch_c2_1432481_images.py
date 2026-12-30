import base64,json,re,subprocess
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); G=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; OUT=REPO/"results/validation/adaptive_increment_controller_v1/c2_reduced_1432481_images_20261230/evidence"; OUT.mkdir(parents=True,exist_ok=True); RD="/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v2d030_reduced_fresh_r2_lq64_entryq"
def sh(cmd): return subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",cmd,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(REPO))
def fetch(remote,dest):
 r=sh(f"base64 -w 0 {remote}"); lines=[x.strip() for x in r.stdout.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+",(x.strip() or "!"))]
 if not lines or r.returncode!=0: print("MISS",remote,r.returncode); return None
 d=base64.b64decode(max(lines,key=len)); dest.write_bytes(d); print("OK",dest.relative_to(OUT),len(d)); return d
fetch(f"{RD}/attempts/cycle05_att01_h0/mesh_damage_snapshot.json",OUT/"cycle05_att01_h0_snapshot.json")
fetch(f"{RD}/attempts/cycle06_att03_h0/mesh_damage_snapshot.json",OUT/"cycle06_att03_h0_snapshot.json")
fetch(f"{RD}/attempts/cycle05_att01_h0/prepare_meta.json",OUT/"cycle05_att01_h0_prepare_meta.json")
fetch(f"{RD}/attempts/cycle06_att03_h0/prepare_meta.json",OUT/"cycle06_att03_h0_prepare_meta.json")
fetch(f"{RD}/checkpoint.json",OUT/"checkpoint_latest.json")
print("REMOTE_DATE",sh("date -u '+%Y-%m-%dT%H:%M:%SZ'").stdout.strip())
