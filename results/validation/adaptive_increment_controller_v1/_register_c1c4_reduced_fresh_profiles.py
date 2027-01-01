import json,re
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); B=json.loads((REPO/"results/validation/adaptive_increment_controller_v1/C1_C4_REDUCED_FRESH_STEP0_PREVIEW_BUILD_20270101.json").read_text(encoding="utf-8")); PF=REPO/"scripts/hpc/preflight_package49_authorization.py"; GUARD=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; TR=REPO/"scripts/hpc/autonomous_driver_trust_root.py"
for _r in B["jobs"]:
 _r["run_dir"] = _r.get("run_dir") or json.loads((REPO/_r["manifest_path"]).read_text(encoding="utf-8"))["remote_run_dir"]
txt=PF.read_text(encoding="utf-8"); blocks=[]
for r in B["jobs"]:
 cid=r["contract_id"]
 if f"'{cid}':" in txt: continue
 blocks.append(f"    '{cid}': {{\n        'job': '{r['job_name']}', 'job_kind': 'SOLVE', 'run_dir': '{r['run_dir']}',\n        'manifest_filename': '{r['manifest_name']}', 'manifest_sha': '{r['manifest_sha256'].upper()}',\n        'pbs': '{r['pbs_name']}', 'pbs_sha': '{r['pbs_sha256'].upper()}',\n        'bundle_filename': '{r['bundle_name']}', 'bundle_sha': '{r['bundle_sha256'].upper()}',\n        'config_filename': '{Path(r['config_path']).name}',\n        'notif_sha': '{r['notif_sha256'].upper()}', 'command_sha': '{r['command_sha256'].upper()}',\n        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n    }},\n")
if blocks:
 marker="AUTODRV_PROFILES = {\n"; assert marker in txt; PF.write_text(txt.replace(marker,marker+"".join(blocks),1),encoding="utf-8",newline="\n"); print("preflight added",len(blocks))
else: print("preflight already present")
txt=GUARD.read_text(encoding="utf-8"); add_lines=[]
for r,var in zip(B["jobs"],["$isAutodrvC1REDUCEDFRESHR1","$isAutodrvC4REDUCEDFRESHR1"]):
 if var+" =" in txt: continue
 toks="|".join([r["manifest_name"].replace(".","\\."),r["pbs_name"].replace(".","\\."),r["bundle_name"].replace(".","\\."),"job_notifications\\.sh"])
 line=f"    {var} = ($RemotePath -match '^{re.escape(r['run_dir'])}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
 add_lines.append(line)
if add_lines:
 marker="$isAutodrvC1LPCFRESHR1 = ($RemotePath -match"; assert marker in txt
 txt=txt.replace(marker,"".join(add_lines)+marker,1)
 cond="$isAutodrvC1LPCFRESHR1 -or"
 assert cond in txt
 txt=txt.replace(cond,"$isAutodrvC1REDUCEDFRESHR1 -or $isAutodrvC4REDUCEDFRESHR1 -or "+cond,1)
 GUARD.write_text(txt,encoding="utf-8",newline="\n"); print("guard added",len(add_lines))
else: print("guard already present")
txt=TR.read_text(encoding="utf-8"); blocks=[]
for r in B["jobs"]:
 cid=r["contract_id"]
 if f'"{cid}": _variant_profile(' in txt: continue
 man=json.loads((REPO/r["manifest_path"]).read_text(encoding="utf-8"))
 blocks.append(f'    "{cid}": _variant_profile(\n        "{cid}",\n        "{man["campaign_id"]}",\n        "{man["operation_id"]}",\n        "{r["job_name"]}",\n        "{r["run_dir"]}",\n        "{r["pbs_name"]}", "{r["pbs_sha256"].upper()}",\n        "{r["manifest_name"]}", "{r["manifest_sha256"].upper()}",\n        "{r["bundle_name"]}", "{r["bundle_sha256"].upper()}",\n        "{Path(r["config_path"]).name}", "{r["command_sha256"].upper()}",\n        walltime_hours=168, memory_gb=64,\n    ),\n')
if blocks:
 marker="PROFILES = {\n"; assert marker in txt; TR.write_text(txt.replace(marker,marker+"".join(blocks),1),encoding="utf-8",newline="\n"); print("trust added",len(blocks))
else: print("trust already present")
