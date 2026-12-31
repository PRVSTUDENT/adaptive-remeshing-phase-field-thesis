import json,re
from pathlib import Path
REPO=Path(r"D:\Master thesis\autonomous-driver-v1"); r=json.loads((REPO/"results/validation/adaptive_increment_controller_v1/C2_PREDICTIVE_V2_R1_PACKAGE_BUILD_20261231.json").read_text()); cid=r["contract_id"]
PF=REPO/"scripts/hpc/preflight_package49_authorization.py"; GUARD=REPO/".agents/scripts/Invoke-GuardedSsh.ps1"; TR=REPO/"scripts/hpc/autonomous_driver_trust_root.py"
txt=PF.read_text(encoding="utf-8")
if f"'{cid}':" not in txt:
 blk=f"    '{cid}': {{\n        'job': '{r['job_name']}', 'job_kind': 'SOLVE', 'run_dir': '{r['run_dir']}',\n        'manifest_filename': '{r['manifest_name']}', 'manifest_sha': '{r['manifest_sha256'].upper()}',\n        'pbs': '{r['pbs_name']}', 'pbs_sha': '{r['pbs_sha256'].upper()}',\n        'bundle_filename': '{r['bundle_name']}', 'bundle_sha': '{r['bundle_sha256'].upper()}',\n        'config_filename': '{Path(r['config_path']).name}',\n        'notif_sha': '{r['notif_sha256'].upper()}', 'command_sha': '{r['command_sha256'].upper()}',\n        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n    }},\n"; marker="AUTODRV_PROFILES = {\n"; assert marker in txt; PF.write_text(txt.replace(marker,marker+blk,1),encoding="utf-8",newline="\n"); print("preflight added")
txt=GUARD.read_text(encoding="utf-8"); var="$isAutodrvC2PREDICTIVEV2R1"
if var+" =" not in txt:
 toks="|".join([r["manifest_name"].replace(".","\\."),r["pbs_name"].replace(".","\\."),r["bundle_name"].replace(".","\\."),"job_notifications\\.sh"])
 line=f"    {var} = ($RemotePath -match '^{re.escape(r['run_dir'])}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
 marker="$isAutodrvC3REDUCEDFRESHR1 = ($RemotePath -match"; idx=txt.find(marker); assert idx>=0; line_end=txt.find("\n",idx); txt=txt[:line_end+1]+line+txt[line_end+1:]
 m=re.search(r"-not \(\$isAutodrv[A-Za-z0-9_]+ -or",txt); assert m; txt=txt[:m.start()]+f"-not ({var} -or "+txt[m.start()+len("-not ("):]
 GUARD.write_text(txt,encoding="utf-8",newline="\n"); print("allowlist added")
txt=TR.read_text(encoding="utf-8")
if f'"{cid}": _variant_profile(' not in txt:
 man=json.loads((REPO/r["manifest_path"]).read_text(encoding="utf-8")); blk=f'    "{cid}": _variant_profile(\n        "{cid}",\n        "{man["campaign_id"]}",\n        "{man["operation_id"]}",\n        "{r["job_name"]}",\n        "{r["run_dir"]}",\n        "{r["pbs_name"]}", "{r["pbs_sha256"].upper()}",\n        "{r["manifest_name"]}", "{r["manifest_sha256"].upper()}",\n        "{r["bundle_name"]}", "{r["bundle_sha256"].upper()}",\n        "{r["config_path"].split("/")[-1]}", "{r["command_sha256"].upper()}",\n        walltime_hours=168, memory_gb=64,\n    ),\n'; marker="PROFILES = {\n"; assert marker in txt; TR.write_text(txt.replace(marker,marker+blk,1),encoding="utf-8",newline="\n"); print("trust added")
