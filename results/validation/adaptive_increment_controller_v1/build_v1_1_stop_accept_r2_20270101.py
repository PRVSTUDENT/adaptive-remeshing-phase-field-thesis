#!/usr/bin/env python3
"""Build REDUCED V1.1 STOP-AND-ACCEPT R2 (generic Step-1-Hold guard fix + pre_patch_shift_l0_mult=2.5)."""
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
CFG = HERE / "autonomous_driver_configs"
sys.path.insert(0, str(HERE))

import autonomous_driver_v1 as core
import build_autodrv_stageb_packages as stageb


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()


def main():
    src_cfg = json.loads((CFG / "case2_reduced_v1_1_stop_accept_r1.json").read_text(encoding="utf-8"))
    cfg = copy.deepcopy(src_cfg)
    cfg["title"] = "Case 2 REDUCED V1.1 STOP-AND-ACCEPT R2 (Step-1-Hold guard fix + pre_patch_shift 2.5*l0)"
    cfg["status"] = "CONFIGURED_V1_1_STOP_ACCEPT_R2"
    cfg["variant"] = "CASE2_REDUCED_V1_1_STOP_ACCEPT_R2"
    cfg["cycle"]["stop_and_accept"]["pre_patch_shift_l0_mult"] = 2.5
    cfg["cycle"]["stop_and_accept"]["notes"] = (
        src_cfg["cycle"]["stop_and_accept"]["notes"]
        + " | R2 fix (from 1432695 cycle07): Step-1-Hold never triggers stop-and-accept; INCOMPLETE_TWO_STEP_OUTPUT routes to graded safety local_patch_retry; pre_patch_shift_l0_mult=2.5."
    )
    dst = CFG / "case2_reduced_v1_1_stop_accept_r2.json"
    dst.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    loaded = core.load_case_config(path=dst)
    core.validate_case_config(loaded)

    job_name = "PK_AUTODRV_C2_SINGLEJOB_EQ_V1_1_STOP_ACCEPT_R2"
    out_dir = "P1_case2_singlejob_v1_1_stop_accept_r2_lq64_entryq"
    bundle_name = "AUTODRV_C2_V1_1_STOP_ACCEPT_R2_BUNDLE.tar.gz"
    pbs_name = f"submit_{job_name}.pbs"
    manifest_name = f"M1_{job_name}_MANIFEST.json"
    run_dir = "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_1_stop_accept_r2_lq64_entryq"
    contract_id = "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V1_1_STOP_ACCEPT_R2"

    pspec = {
        "case_id": "case2",
        "config_name": dst.name,
        "out_dir": out_dir,
        "bundle_name": bundle_name,
        "pbs_name": pbs_name,
        "manifest_name": manifest_name,
        "job_name": job_name,
        "run_dir": run_dir,
        "contract_id": contract_id,
        "batch_name": f"M1_{job_name}",
        "campaign_id": "AUTODRV_V1_1_CASE2_STOP_ACCEPT_R2",
        "operation_id": "AUTODRV_V1_1_CASE2_SINGLEJOB_RUN_STOP_ACCEPT_R2",
        "purpose": "Case2 REDUCED V1.1 STOP-AND-ACCEPT R2 resubmission after 1432695 cycle07 Step-1-Hold premature trigger bug fix: Step-1-Hold never triggers stop-and-accept, INCOMPLETE_TWO_STEP_OUTPUT routes to local_patch_retry, pre_patch_shift_l0_mult=2.5. All physics/gates/healing=0/documented snap/rollback max 3 unchanged.",
        "walltime": "168:00:00",
        "walltime_hours": 168,
        "memory_gb": 64,
    }
    built = stageb.build_one(pspec)
    od = ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1" / out_dir

    # Register in preflight, Invoke-GuardedSsh, trust root
    pf = ROOT / "scripts/hpc/preflight_package49_authorization.py"
    txt = pf.read_text(encoding="utf-8")
    if f"'{contract_id}':" not in txt:
        block = (
            f"    '{contract_id}': {{\n"
            f"        'job': '{job_name}', 'job_kind': 'SOLVE', 'run_dir': '{run_dir}',\n"
            f"        'manifest_filename': '{manifest_name}', 'manifest_sha': '{built['manifest_sha256'].upper()}',\n"
            f"        'pbs': '{pbs_name}', 'pbs_sha': '{built['pbs_sha256'].upper()}',\n"
            f"        'bundle_filename': '{bundle_name}', 'bundle_sha': '{built['bundle_sha256'].upper()}',\n"
            f"        'config_filename': '{dst.name}',\n"
            f"        'notif_sha': '{built['notif_sha256'].upper()}', 'command_sha': '{built['command_sha256'].upper()}',\n"
            f"        'walltime_hours': 168, 'memory_gb': 64, 'queue': 'longq',\n"
            f"    }},\n"
        )
        pf.write_text(txt.replace("AUTODRV_PROFILES = {\n", "AUTODRV_PROFILES = {\n" + block, 1), encoding="utf-8", newline="\n")

    guard = ROOT / ".agents/scripts/Invoke-GuardedSsh.ps1"
    gtxt = guard.read_text(encoding="utf-8")
    var = "$isAutodrvC2V11STOPACCR2"
    if var + " =" not in gtxt:
        toks = "|".join([
            manifest_name.replace(".", "\\."),
            pbs_name.replace(".", "\\."),
            bundle_name.replace(".", "\\."),
            "job_notifications\\.sh",
        ])
        line = f"    {var} = ($RemotePath -match '^{re.escape(run_dir)}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
        gtxt = gtxt.replace("$isAutodrvC2V11STOPACC = ($RemotePath -match", line + "$isAutodrvC2V11STOPACC = ($RemotePath -match", 1)
        gtxt = gtxt.replace("$isAutodrvC2V11STOPACC -or", f"{var} -or $isAutodrvC2V11STOPACC -or", 1)
        guard.write_text(gtxt, encoding="utf-8", newline="\n")

    tr = ROOT / "scripts/hpc/autonomous_driver_trust_root.py"
    ttxt = tr.read_text(encoding="utf-8")
    if f'"{contract_id}": _variant_profile(' not in ttxt:
        man = json.loads((od / manifest_name).read_text(encoding="utf-8"))
        block = (
            f'    "{contract_id}": _variant_profile(\n'
            f'        "{contract_id}",\n'
            f'        "{man["campaign_id"]}",\n'
            f'        "{man["operation_id"]}",\n'
            f'        "{job_name}",\n'
            f'        "{run_dir}",\n'
            f'        "{pbs_name}", "{built["pbs_sha256"].upper()}",\n'
            f'        "{manifest_name}", "{built["manifest_sha256"].upper()}",\n'
            f'        "{bundle_name}", "{built["bundle_sha256"].upper()}",\n'
            f'        "{dst.name}", "{built["command_sha256"].upper()}",\n'
            f'        walltime_hours=168, memory_gb=64,\n'
            f'    ),\n'
        )
        tr.write_text(ttxt.replace("PROFILES = {\n", "PROFILES = {\n" + block, 1), encoding="utf-8", newline="\n")

    out_json = HERE / "V1_1_STOP_ACCEPT_R2_BUILD_20270101.json"
    out_json.write_text(json.dumps({
        "schema": "V1_1_STOP_ACCEPT_R2_BUILD_20270101_V1",
        "supersedes_job": "1432695.mmaster02",
        "fix_summary": "Step-1-Hold never triggers stop-and-accept; INCOMPLETE_TWO_STEP_OUTPUT on sa_triggered routes to local_patch_retry; pre_patch_shift_l0_mult=2.5.",
        "source_shas": {
            "autonomous_driver_v1.py": sha(HERE / "autonomous_driver_v1.py"),
            "autonomous_driver_abaqus.py": sha(HERE / "autonomous_driver_abaqus.py"),
            "live_odb_metrics_producer.py": sha(HERE / "live_odb_metrics_producer.py"),
        },
        "case2_r2": {
            "job_name": job_name,
            "contract_id": contract_id,
            "run_dir": run_dir,
            "out_dir": out_dir,
            "config_path": str(dst.relative_to(ROOT)).replace("\\", "/"),
            "config_sha256": sha(dst),
            "manifest_name": manifest_name,
            "manifest_sha256": built["manifest_sha256"],
            "pbs_name": pbs_name,
            "pbs_sha256": built["pbs_sha256"],
            "bundle_name": bundle_name,
            "bundle_sha256": built["bundle_sha256"],
        },
    }, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("C2_R2_BUILT:", job_name, "cfg=", sha(dst), "man=", built["manifest_sha256"], "pbs=", built["pbs_sha256"], "bun=", built["bundle_sha256"])


if __name__ == "__main__":
    main()
