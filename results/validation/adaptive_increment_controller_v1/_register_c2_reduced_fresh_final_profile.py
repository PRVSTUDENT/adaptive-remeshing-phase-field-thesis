import json
import re
from pathlib import Path

REPO = Path(r"D:\Master thesis\autonomous-driver-v1")
B = json.loads((REPO / "results/validation/adaptive_increment_controller_v1/C2_REDUCED_FRESH_FINAL_STEP0_PREVIEW_BUILD_20270101.json").read_text(encoding="utf-8"))
PF = REPO / "scripts/hpc/preflight_package49_authorization.py"
GUARD = REPO / ".agents/scripts/Invoke-GuardedSsh.ps1"
TR = REPO / "scripts/hpc/autonomous_driver_trust_root.py"

r = B["job"]
cid = r["contract_id"]

# 1. preflight_package49_authorization.py
txt = PF.read_text(encoding="utf-8")
if f"'{cid}':" not in txt:
    block = (
        f"    '{cid}': {{\n"
        f"        'job': '{r['job_name']}', 'job_kind': 'SOLVE', 'run_dir': '{r['run_dir']}',\n"
        f"        'manifest_filename': '{r['manifest_name']}', 'manifest_sha': '{r['manifest_sha256'].upper()}',\n"
        f"        'pbs': '{r['pbs_name']}', 'pbs_sha': '{r['pbs_sha256'].upper()}',\n"
        f"        'bundle_filename': '{r['bundle_name']}', 'bundle_sha': '{r['bundle_sha256'].upper()}',\n"
        f"        'config_filename': '{Path(r['config_path']).name}',\n"
        f"        'notif_sha': '{r['notif_sha256'].upper()}', 'command_sha': '{r['command_sha256'].upper()}',\n"
        f"        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n"
        f"    }},\n"
    )
    marker = "AUTODRV_PROFILES = {\n"
    assert marker in txt
    PF.write_text(txt.replace(marker, marker + block, 1), encoding="utf-8", newline="\n")
    print("preflight added 1")
else:
    print("preflight already present")

# 2. Invoke-GuardedSsh.ps1
txt = GUARD.read_text(encoding="utf-8")
var = "$isAutodrvC2REDUCEDFRESHFINALR1"
if var + " =" not in txt:
    toks = "|".join([
        r["manifest_name"].replace(".", "\\."),
        r["pbs_name"].replace(".", "\\."),
        r["bundle_name"].replace(".", "\\."),
        "job_notifications\\.sh",
    ])
    line = f"    {var} = ($RemotePath -match '^{re.escape(r['run_dir'])}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
    marker = "$isAutodrvC1REDUCEDFRESHR1 = ($RemotePath -match"
    assert marker in txt
    txt = txt.replace(marker, line + marker, 1)
    cond = "$isAutodrvC1REDUCEDFRESHR1 -or"
    assert cond in txt
    txt = txt.replace(cond, f"{var} -or " + cond, 1)
    GUARD.write_text(txt, encoding="utf-8", newline="\n")
    print("guard added 1")
else:
    print("guard already present")

# 3. autonomous_driver_trust_root.py
txt = TR.read_text(encoding="utf-8")
if f'"{cid}": _variant_profile(' not in txt:
    man = json.loads((REPO / r["manifest_path"]).read_text(encoding="utf-8"))
    block = (
        f'    "{cid}": _variant_profile(\n'
        f'        "{cid}",\n'
        f'        "{man["campaign_id"]}",\n'
        f'        "{man["operation_id"]}",\n'
        f'        "{r["job_name"]}",\n'
        f'        "{r["run_dir"]}",\n'
        f'        "{r["pbs_name"]}", "{r["pbs_sha256"].upper()}",\n'
        f'        "{r["manifest_name"]}", "{r["manifest_sha256"].upper()}",\n'
        f'        "{r["bundle_name"]}", "{r["bundle_sha256"].upper()}",\n'
        f'        "{Path(r["config_path"]).name}", "{r["command_sha256"].upper()}",\n'
        f'        walltime_hours=168, memory_gb=64,\n'
        f'    ),\n'
    )
    marker = "PROFILES = {\n"
    assert marker in txt
    TR.write_text(txt.replace(marker, marker + block, 1), encoding="utf-8", newline="\n")
    print("trust added 1")
else:
    print("trust already present")
