import base64,re,subprocess,json
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); BASE=REPO/"results/validation/adaptive_increment_controller_v1"; G=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"
def sh(c): return subprocess.run(["powershell","-NoProfile","-ExecutionPolicy","Bypass","-File",str(G),"-RemoteCommand",c,"-TimeoutSeconds","120"],capture_output=True,text=True,cwd=str(REPO))
def fetch(rem,dst):
 r=sh("base64 -w 0 "+rem); lines=[x.strip() for x in r.stdout.splitlines() if re.fullmatch(r"[A-Za-z0-9+/=]+",(x.strip() or "!"))]
 if not lines or r.returncode: print("MISS",rem); return False
 d=base64.b64decode(max(lines,key=len)); dst.parent.mkdir(parents=True,exist_ok=True); dst.write_bytes(d); print("OK",dst.name,len(d)); return True
jobs={
 "1432524":("/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_reduced_fresh_r1_lq64_entryq","cycle09_att02_h0","cycle10_att04_h3"),
 "1432180":("/scratchtemp/pr21vyci/runs/mode1_autodrv_c3_v2d030_fresh_r1_lq64_entryq","cycle09_att02_h0_r4","cycle10_att04_h3_r4"),
 "1432575":("/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_predictive_v2_r1_lq64_entryq","cycle07_att01_h0",None),
}
for jid,(rd,acc,final) in jobs.items():
 out=BASE/f"harvest_{jid}_20261231"; out.mkdir(parents=True,exist_ok=True)
 for fn in ["checkpoint.json","run_summary.json","full_history.json","cost_accounting.json","cycle_cost_breakdown.json","config_snapshot.json","driver.log.jsonl"]:
  fetch(rd+"/"+fn,out/fn)
 fetch(rd+"/attempts/"+acc+"/mesh_damage_snapshot.json",out/"accepted_snapshot.json"); fetch(rd+"/attempts/"+acc+"/prepare_meta.json",out/"accepted_prepare_meta.json")
 if final:
  fetch(rd+"/attempts/"+final+"/mesh_damage_snapshot.json",out/"final_attempt_snapshot.json"); fetch(rd+"/attempts/"+final+"/prepare_meta.json",out/"final_attempt_prepare_meta.json")
 print("FETCHED",jid)
