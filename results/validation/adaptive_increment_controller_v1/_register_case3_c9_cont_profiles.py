import json,re
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); HERE=REPO/"results/validation/adaptive_increment_controller_v1"; r=json.loads((HERE/"CASE3_C9CONT_CONFIG_PACKAGE_BUILD_20261231.json").read_text()); PF=REPO/"scripts/hpc/preflight_package49_authorization.py"; GUARD=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; TR=REPO/"scripts/hpc/autonomous_driver_trust_root.py"
for job in r["jobs"]:
 cid=job["contract_id"]
 txt=PF.read_text(encoding="utf-8")
 if f"'{cid}':" not in txt:
  blk=f"    '{cid}': {{\n        'job': '{job['job_name']}', 'job_kind': 'SOLVE', 'run_dir': '{job['run_dir']}',\n        'manifest_filename': '{job['manifest_name']}', 'manifest_sha': '{job['manifest_sha256'].upper()}',\n        'pbs': '{job['pbs_name']}', 'pbs_sha': '{job['pbs_sha256'].upper()}',\n        'bundle_filename': '{job['bundle_name']}', 'bundle_sha': '{job['bundle_sha256'].upper()}',\n        'config_filename': '{Path(job['config_path']).name}',\n        'notif_sha': '{job['notif_sha256'].upper()}', 'command_sha': '{job['command_sha256'].upper()}',\n        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n    }},\n"; marker="AUTODRV_PROFILES = {\n"; assert marker in txt; PF.write_text(txt.replace(marker,marker+blk,1),encoding="utf-8",newline="\n"); print("preflight added",cid)
 txt=GUARD.read_text(encoding="utf-8"); var="$isAutodrv"+re.sub(r"[^A-Za-z0-9]","",cid)
 if var+" =" not in txt:
  toks="|".join([job["manifest_name"].replace(".","\\."),job["pbs_name"].replace(".","\\."),job["bundle_name"].replace(".","\\."),"job_notifications\\.sh"])
  line=f"    {var} = ($RemotePath -match '^{re.escape(job['run_dir'])}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
  marker="$isAutodrvC3REDUCEDFRESHR1 = ($RemotePath -match"; idx=txt.find(marker); assert idx>=0; le=txt.find("\n",idx); txt=txt[:le+1]+line+txt[le+1:]
  m=re.search(r"-not \(\$isAutodrv[A-Za-z0-9_]+ -or",txt); assert m; txt=txt[:m.start()]+f"-not ({var} -or "+txt[m.start()+len("-not ("):]; GUARD.write_text(txt,encoding="utf-8",newline="\n"); print("allowlist added",var)
 txt=TR.read_text(encoding="utf-8")
 if f'"{cid}": _variant_profile(' not in txt:
  man=json.loads((REPO/job["manifest_path"]).read_text(encoding="utf-8")); blk=f'    "{cid}": _variant_profile(\n        "{cid}",\n        "{man["campaign_id"]}",\n        "{man["operation_id"]}",\n        "{job["job_name"]}",\n        "{job["run_dir"]}",\n        "{job["pbs_name"]}", "{job["pbs_sha256"].upper()}",\n        "{job["manifest_name"]}", "{job["manifest_sha256"].upper()}",\n        "{job["bundle_name"]}", "{job["bundle_sha256"].upper()}",\n        "{Path(job["config_path"]).name}", "{job["command_sha256"].upper()}",\n        walltime_hours=168, memory_gb=64,\n    ),\n'; marker="PROFILES = {\n"; assert marker in txt; TR.write_text(txt.replace(marker,marker+blk,1),encoding="utf-8",newline="\n"); print("trust added",cid)
