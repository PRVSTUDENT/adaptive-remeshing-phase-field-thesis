#!/usr/bin/env python3
"""Build Case2 REDUCED V1.1 STOP-AND-ACCEPT R5 resume from accepted cycle9 checkpoint."""
import copy, hashlib, json, re, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
CFG = HERE / "autonomous_driver_configs"
sys.path.insert(0, str(HERE))
import autonomous_driver_v1 as core
import build_autodrv_stageb_packages as stageb

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()

def main():
    src_path = CFG / "case2_reduced_v1_1_stop_accept_r4_resume_c9.json"
    src_cfg = json.loads(src_path.read_text(encoding="utf-8"))
    cfg = copy.deepcopy(src_cfg)
    cfg["title"] = "Case 2 REDUCED V1.1 STOP-AND-ACCEPT R5 (resume from accepted cycle9; R2 c10 local-patch center-coverage fix + cost classification fix)"
    cfg["status"] = "CONFIGURED_V1_1_STOP_ACCEPT_R5_RESUME_C9"
    cfg["variant"] = "CASE2_REDUCED_V1_1_STOP_ACCEPT_R5_RESUME_C9"
    rb = cfg["cycle"]["rollback"]
    rb["resume_from_accepted_cycle"] = 17
    rb["allow_config_change_on_resume"] = True
    rb["allow_config_change_on_snap_resume"] = True
    rb["restart_last_accepted_on_resume"] = False
    rb["resume_after_terminal_snap"] = True
    cfg["cycle"]["stop_and_accept"]["notes"] = (
        src_cfg["cycle"]["stop_and_accept"]["notes"]
        + " | R5 (HND-117): resume from R4 1432707 accepted cycle17 (cycle17_att01_h0_r2, u2=0.00605764, RF2=0.41642238=75.53% peak) after c10-c17 identical-7408 tiny stop-and-accept loop; generic pre-solve headroom audit and bounded +2*l0 ahead/lateral local-patch/core enlargement with changed-mesh-hash requirement prevents tiny loop; no blind trigger suppression; gates/healing/force-hold/document-snap unchanged."
    )
    cfg["lineage_provenance"] = {
        "schema": "V1_1_R2_TO_R5_RESUME_PROVENANCE_V1",
        "source_job_id": "1432707.mmaster02",
        "source_framework": "REDUCED V1.1 STOP-AND-ACCEPT R2",
        "continuation_framework": "REDUCED V1.1 STOP-AND-ACCEPT R5 (generic local-patch center coverage/exemption + cost classification fix)",
        "accepted_cycle": 17,
        "accepted_attempt_id": "cycle17_att01_h0_r2",
        "source_checkpoint_status": "R4_CANCELLED_TINY_LOOP_PRESERVED_ACCEPTED17",
        "source_termination_reason": "R4 1432707 qdel F Exit271 tiny-loop after accepted17/c10-c17 identical7408 d50=1.375l0",
        "same_run_dir_lineage_inherited": True,
        "mixed_lineage_disclosed": True,
        "physics_mesh_rejection_rollback_healing_unchanged": True,
    }
    dst = CFG / "case2_reduced_v1_1_stop_accept_r5_resume_c17.json"
    dst.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    loaded = core.load_case_config(path=dst)
    core.validate_case_config(loaded)
    cp = core.assert_resume_checkpoint(HERE / "preserve_1432707_r4_tiny_loop_20270101", loaded)
    assert cp["case_id"] == "case2" and int(cp.get("accepted_cycles") or 0) >= 17
    acc = [r for r in json.loads((HERE / "preserve_1432707_r4_tiny_loop_20270101/full_history.json").read_text(encoding="utf-8"))["rows"]
           if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True and int(r.get("cycle") or 0) == 17]
    assert acc, "accepted cycle17 row missing"

    job_name = "PK_AUTODRV_C2_SINGLEJOB_EQ_V1_1_STOP_ACCEPT_R5"
    out_dir = "P1_case2_singlejob_v1_1_stop_accept_r5_lq64_entryq"
    bundle_name = "AUTODRV_C2_V1_1_STOP_ACCEPT_R5_BUNDLE.tar.gz"
    pbs_name = f"submit_{job_name}.pbs"
    manifest_name = f"M1_{job_name}_MANIFEST.json"
    run_dir = "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_1_stop_accept_r2_lq64_entryq"
    contract_id = "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V1_1_STOP_ACCEPT_R5"
    pspec = {
        "case_id": "case2", "config_name": dst.name, "out_dir": out_dir,
        "bundle_name": bundle_name, "pbs_name": pbs_name, "manifest_name": manifest_name,
        "job_name": job_name, "run_dir": run_dir, "contract_id": contract_id,
        "batch_name": f"M1_{job_name}",
        "campaign_id": "AUTODRV_V1_1_CASE2_STOP_ACCEPT_R5",
        "operation_id": "AUTODRV_V1_1_CASE2_SINGLEJOB_RUN_STOP_ACCEPT_R5",
        "purpose": "Case2 REDUCED V1.1 STOP-AND-ACCEPT R5 resume from R4 1432707 accepted cycle17 (cycle17_att01_h0_r2): generic pre-solve hotspot headroom audit and bounded +2*l0 ahead/lateral local-patch/core enlargement (changed mesh hash mandatory, no blind trigger suppression) preventing c10-c17 identical-mesh tiny cycles; same R2 run_dir explicit resume; physics/gates/healing/force-hold/document-snap unchanged.",
        "walltime": "168:00:00", "walltime_hours": 168, "memory_gb": 64,
    }
    built = stageb.build_one(pspec)
    od = ROOT / "models/pandey_kumar_mode1/336_autonomous_driver_v1" / out_dir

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
    var = "$isAutodrvC2V11STOPACCR5"
    if var + " =" not in gtxt:
        toks = "|".join([manifest_name.replace(".", "\\."), pbs_name.replace(".", "\\."),
                         bundle_name.replace(".", "\\."), "job_notifications\\.sh"])
        line = f"    {var} = ($RemotePath -match '^{re.escape(run_dir)}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
        anchor = "$isAutodrvC2V11STOPACCR4 = ($RemotePath"
        if anchor in gtxt:
            gtxt = gtxt.replace(anchor, line + anchor, 1)
        else:
            raise RuntimeError("Guard R2 anchor not found")
        if "$isAutodrvC2V11STOPACCR4 -or" in gtxt:
            gtxt = gtxt.replace("$isAutodrvC2V11STOPACCR4 -or", f"{var} -or $isAutodrvC2V11STOPACCR4 -or", 1)
        else:
            raise RuntimeError("Guard R2 OR condition not found")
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

    diff = {"schema": "V1_1_STOP_ACCEPT_R5_CONFIG_DIFF_V1", "date": "2027-01-01", "base": str(src_path.relative_to(ROOT)).replace("\\", "/"), "base_sha256": sha(src_path), "diffs": []}
    def walk(a, b, prefix=""):
        for k in sorted(set(a) | set(b)):
            p = f"{prefix}.{k}" if prefix else k
            if k not in a: diff["diffs"].append({"path": p, "first": b[k], "second": "<absent>"})
            elif k not in b: diff["diffs"].append({"path": p, "first": "<absent>", "second": a[k]})
            elif isinstance(a[k], dict) and isinstance(b[k], dict): walk(a[k], b[k], p)
            elif a[k] != b[k]: diff["diffs"].append({"path": p, "first": a[k], "second": b[k]})
    walk(cfg, src_cfg)
    diffp = HERE / "V1_1_STOP_ACCEPT_R5_CONFIG_DIFF_20270101.json"
    diffp.write_text(json.dumps(diff, indent=2) + "\n", encoding="utf-8", newline="\n")

    out_json = HERE / "V1_1_STOP_ACCEPT_R5_BUILD_20270101.json"
    out_json.write_text(json.dumps({
        "schema": "V1_1_STOP_ACCEPT_R5_BUILD_20270101_V1",
        "source_job": "1432707.mmaster02",
        "resume_cycle": 17,
        "accepted_attempt": acc[-1].get("attempt_id"),
        "accepted_u2_mm": acc[-1].get("u2_end_mm"),
        "accepted_rf2_kN": acc[-1].get("rf2_end_kN"),
        "source_checkpoint_status": cp.get("status"),
        "source_shas": {
            "autonomous_driver_v1.py": sha(HERE / "autonomous_driver_v1.py"),
            "autonomous_driver_abaqus.py": sha(HERE / "autonomous_driver_abaqus.py"),
            "live_odb_metrics_producer.py": sha(HERE / "live_odb_metrics_producer.py"),
        },
        "config_path": str(dst.relative_to(ROOT)).replace("\\", "/"),
        "config_sha256": sha(dst),
        "config_diff_path": str(diffp.relative_to(ROOT)).replace("\\", "/"),
        "config_diff_sha256": sha(diffp),
        "job_name": job_name,
        "contract_id": contract_id,
        "run_dir": run_dir,
        "out_dir": out_dir,
        "manifest_name": manifest_name,
        "manifest_sha256": built["manifest_sha256"],
        "pbs_name": pbs_name,
        "pbs_sha256": built["pbs_sha256"],
        "bundle_name": bundle_name,
        "bundle_sha256": built["bundle_sha256"],
        "command_sha256": built["command_sha256"],
        "notif_sha256": built["notif_sha256"],
        "step0_inherited": {"from": "1432697_r2", "elems": 6371, "q4": 4995, "t3": 1376, "nodes": 5956},
        "assertion": {"pass": True, "checkpoint_accepted_cycles": cp.get("accepted_cycles"), "target_cycle": 17,
                       "explicit_resume_from_accepted_cycle": 17, "same_run_dir_lineage_inherited": True},
    }, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("C2_R5_BUILT:", job_name, "cfg=", sha(dst), "man=", built["manifest_sha256"], "pbs=", built["pbs_sha256"], "bun=", built["bundle_sha256"], "diff=", len(diff["diffs"]))

if __name__ == "__main__":
    main()
