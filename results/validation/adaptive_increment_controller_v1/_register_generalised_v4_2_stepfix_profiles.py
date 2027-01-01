import json,re,sys
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); r=json.loads((REPO/"results/validation/adaptive_increment_controller_v1/GENERALISED_V4_2_STEPFIX_PACKAGE_BUILD_20270101.json").read_text()); PF=REPO/"scripts/hpc/preflight_package49_authorization.py"; GUARD=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; TR=REPO/"scripts/hpc/autonomous_driver_trust_root.py"
for job in r["jobs"]:
 cid=job["contract_id"]
 pfblk=f"    '{cid}': {{\n        'job': '{job['job_name']}', 'job_kind': 'SOLVE', 'run_dir': '{job['run_dir']}',\n        'manifest_filename': '{job['manifest_name']}', 'manifest_sha': '{job['manifest_sha256'].upper()}',\n        'pbs': '{job['pbs_name']}', 'pbs_sha': '{job['pbs_sha256'].upper()}',\n        'bundle_filename': '{job['bundle_name']}', 'bundle_sha': '{job['bundle_sha256'].upper()}',\n        'config_filename': '{Path(job['config_path']).name}',\n        'notif_sha': '{job['notif_sha256'].upper()}', 'command_sha': '{job['command_sha256'].upper()}',\n        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n    }},\n"
 txt=PF.read_text(encoding="utf-8")
 if f"'{cid}':" in txt: txt=re.sub(r"    '"+re.escape(cid)+r"': \{.*?\n    \},\n",pfblk,txt,count=1,flags=re.S); print("PF updated",cid)
 else: txt=txt.replace("AUTODRV_PROFILES = {\n","AUTODRV_PROFILES = {\n"+pfblk,1); print("PF added",cid)
 PF.write_text(txt,encoding="utf-8",newline="\n")
 txt=GUARD.read_text(encoding="utf-8"); var="$isAutodrvGV42SF"+re.sub(r"[^A-Za-z0-9]","",cid)
 if var+" =" not in txt:
  toks="|".join([job["manifest_name"].replace(".","\\."),job["pbs_name"].replace(".","\\."),job["bundle_name"].replace(".","\\."),"job_notifications\\.sh"])
  line=f"    {var} = ($RemotePath -match '^{re.escape(job['run_dir'])}/(?:preflight_package49_authorization\\.py|{toks})$')\n"; marker="$isAutodrvC3REDUCEDFRESHR1 = ($RemotePath -match"; idx=txt.find(marker); le=txt.find("\n",idx); txt=txt[:le+1]+line+txt[le+1:]; m=re.search(r"-not \(\$isAutodrv[A-Za-z0-9_]+ -or",txt); txt=txt[:m.start()]+f"-not ({var} -or "+txt[m.start()+len("-not ("):]; GUARD.write_text(txt,encoding="utf-8",newline="\n"); print("GUARD added",var)
 else: print("GUARD existing",var)
 man=json.loads((REPO/job["manifest_path"]).read_text(encoding="utf-8")); trblk=f'    "{cid}": _variant_profile(\n        "{cid}",\n        "{man["campaign_id"]}",\n        "{man["operation_id"]}",\n        "{job["job_name"]}",\n        "{job["run_dir"]}",\n        "{job["pbs_name"]}", "{job["pbs_sha256"].upper()}",\n        "{job["manifest_name"]}", "{job["manifest_sha256"].upper()}",\n        "{job["bundle_name"]}", "{job["bundle_sha256"].upper()}",\n        "{Path(job["config_path"]).name}", "{job["command_sha256"].upper()}",\n        walltime_hours=168, memory_gb=64,\n    ),\n'
 txt=TR.read_text(encoding="utf-8")
 if f'"{cid}": _variant_profile(' in txt: txt=re.sub(r'    "'+re.escape(cid)+r'": _variant_profile\(.*?\n    \),\n',trblk,txt,count=1,flags=re.S); print("TR updated",cid)
 else: txt=txt.replace("PROFILES = {\n","PROFILES = {\n"+trblk,1); print("TR added",cid)
 TR.write_text(txt,encoding="utf-8",newline="\n")
