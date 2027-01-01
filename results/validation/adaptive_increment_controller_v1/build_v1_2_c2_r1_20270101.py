#!/usr/bin/env python3
"""Build Case2 V1.2 trigger-governed larger-advance R1 config/package from R5 accepted cycle19."""
import copy, hashlib, json, re, sys
from pathlib import Path
ROOT = Path(r"D:\Master thesis\autonomous-driver-v1")
HERE = ROOT / "results/validation/adaptive_increment_controller_v1"
CFG = HERE / "autonomous_driver_configs"
sys.path.insert(0, str(HERE))
import autonomous_driver_v1 as core
import build_autodrv_stageb_packages as stageb


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest().upper()


def main():
    src_path = CFG / "case2_reduced_v1_1_stop_accept_r5_resume_c17.json"
    src_cfg = json.loads(src_path.read_text(encoding="utf-8"))
    cfg = copy.deepcopy(src_cfg)
    cfg["title"] = "Case 2 REDUCED V1.2 TRIGGER-GOVERNED LARGER ADVANCE R1 (resume from accepted cycle19; old 0.0003 cap removed as normal stop)"
    cfg["status"] = "CONFIGURED_V1_2_TRIGGER_GOVERNED_ADVANCE_R1"
    cfg["variant"] = "CASE2_REDUCED_V1_2_TRIGGER_GOVERNED_R1_RESUME_C19"
    cfg["framework_version"] = src_cfg.get("framework_version", "") + "_V1_2_TRIGGER_GOVERNED_LARGE_ADVANCE"
    rb = cfg["cycle"]["rollback"]
    rb["resume_from_accepted_cycle"] = 19
    rb["allow_config_change_on_resume"] = True
    rb["allow_config_change_on_snap_resume"] = True
    rb["restart_last_accepted_on_resume"] = False
    rb["resume_after_terminal_snap"] = True
    sa = cfg["cycle"]["stop_and_accept"]
    sa["producer_interval_sec"] = 5.0
    sa["poll_interval_sec"] = 5.0
    sa["notes"] = (
        sa.get("notes", "")
        + " | V1.2 R1 (owner directive 2027-01-01): remove old 0.0003 mm effective cap as normal stopping condition; trigger governs normal cycle length and large safety ceiling (>=3x old cap=0.0009) is adapted from latest accepted hotspot headroom (d50/d30 to h>l0/2 boundary) and recent primary/secondary tip velocity; target ~50-70% available headroom; live stop-and-accept remains hard stop; predictive margin max(1.5l0, expected tip advance before next probe+0.5l0) with 5 s live probes; if ceiling reached without trigger accept and report CAP_GOVERNED then adapt next ceiling; solver max increment unchanged 1e-5; fine stepping retains fine solver increments/triggers but does not restore tiny total-advance cap; arrested primary uses secondary-hotspot/damage-front velocity or large ceiling; rejection/rollback safety net retained (return previous accepted state, exact patch and/or halve planned advance 1/2->1/4->1/8); headroom audit/enlargement, graded guard, healing0, force-hold, documented-snap unchanged; no hard-coded path/hole/coordinates."
    )
    cfg["cycle"]["large_advance_v1_2"] = {
        "enabled": True,
        "old_nominal_cap_mm": 0.0003,
        "min_ceiling_over_old_cap": 3.0,
        "max_ceiling_over_old_cap": 20.0,
        "target_headroom_fraction": 0.60,
        "min_target_headroom_fraction": 0.50,
        "max_target_headroom_fraction": 0.70,
        "headroom_trigger_l0_mult": 1.5,
        "predictive_probe_movement_l0_mult": 0.5,
        "probe_interval_sec": 5.0,
        "fallback_headroom_l0_mult": 2.5,
        "velocity_floor_mm_per_u2": 0.0001,
        "large_ceiling_reached_policy": "CAP_GOVERNED",
        "fine_stepping_keeps_large_total_advance": True,
        "keep_solver_max_increment_unchanged": True,
        "notes": "Generic V1.2 trigger-governed larger advance; no hard-coded Case2 path/coordinates/hole/exit. Displacement cap is safety ceiling only; live trigger hard stop. Old cap 0.0003 was V1.1 fine-stepping effective cap; nominal cfg u2_advance_mm remains 0.0006 and solver step2_max_u2_increment_mm remains 1e-5 (larger advance handled by step2 subdivisions, never larger solver increments).",
    }
    cfg["lineage_provenance"] = {
        "schema": "V1_2_R5_TO_R1_RESUME_PROVENANCE_V1",
        "source_job_id": "1432719.mmaster02",
        "source_framework": "REDUCED V1.1 STOP-AND-ACCEPT R5 (1432719)",
        "continuation_framework": "REDUCED V1.2 TRIGGER-GOVERNED LARGER ADVANCE R1",
        "accepted_cycle": 19,
        "accepted_attempt_id": "cycle19_att01_h0_r3",
        "accepted_u2_mm": 0.00665764,
        "accepted_rf2_kN": 0.4504613,
        "source_checkpoint_status": "R5_PRESERVED_CANCELLED_ONLY_1432719_ACCEPTED19",
        "source_termination_reason": "Owner V1.2 directive: preserve 1432719 exact state/checkpoint then cancel only 1432719; surrogate1432720 and Case4 1432672 undisturbed",
        "same_run_dir_lineage_inherited": True,
        "mixed_lineage_disclosed": True,
        "physics_mesh_rejection_rollback_healing_unchanged": True,
        "old_effective_cap_mm": 0.0003,
        "large_safety_ceiling_min_mm": 0.0009,
    }
    dst = CFG / "case2_reduced_v1_2_trigger_governed_r1_resume_c19.json"
    dst.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8", newline="\n")
    loaded = core.load_case_config(path=dst)
    core.validate_case_config(loaded)
    preserve = HERE / "preserve_1432719_r5_v12_20270101"
    cp = core.assert_resume_checkpoint(preserve, loaded)
    assert cp["case_id"] == "case2" and int(cp.get("accepted_cycles") or 0) >= 19
    rows = json.loads((preserve / "full_history.json").read_text(encoding="utf-8"))["rows"]
    acc = [r for r in rows if r.get("kind") == "CYCLE_ATTEMPT" and r.get("accepted") is True and int(r.get("cycle") or 0) == 19]
    assert acc, "accepted cycle19 row missing"
    assert abs(float(acc[-1].get("u2_end_mm")) - 0.00665764) < 1e-9

    job_name = "PK_AUTODRV_C2_SINGLEJOB_EQ_V1_2_TRIGGER_GOVERNED_R1"
    out_dir = "P1_case2_singlejob_v1_2_trigger_governed_r1_lq64_entryq"
    bundle_name = "AUTODRV_C2_V1_2_TRIGGER_GOVERNED_R1_BUNDLE.tar.gz"
    pbs_name = f"submit_{job_name}.pbs"
    manifest_name = f"M1_{job_name}_MANIFEST.json"
    run_dir = "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_v1_1_stop_accept_r2_lq64_entryq"
    contract_id = "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V1_2_TRIGGER_GOVERNED_R1"
    pspec = {
        "case_id": "case2", "config_name": dst.name, "out_dir": out_dir,
        "bundle_name": bundle_name, "pbs_name": pbs_name, "manifest_name": manifest_name,
        "job_name": job_name, "run_dir": run_dir, "contract_id": contract_id,
        "batch_name": f"M1_{job_name}",
        "campaign_id": "AUTODRV_V1_2_CASE2_TRIGGER_GOVERNED_R1",
        "operation_id": "AUTODRV_V1_2_CASE2_SINGLEJOB_RUN_TRIGGER_GOVERNED_R1",
        "purpose": "Case2 REDUCED V1.2 trigger-governed larger advance R1 resume from preserved R5 1432719 accepted cycle19 (cycle19_att01_h0_r3, u2=0.00665764, RF2=0.4504613=81.7049% complete peak, 18923 elements): remove old 0.0003 cap as normal stop; live trigger hard stop; large safety ceiling >=0.0009 adapted from hotspot headroom and primary/secondary velocity; 5 s probes; CAP_GOVERNED policy; solver max increment 1e-5 unchanged; rejection/rollback/headroom audit/graded guard/healing0/force-hold/document-snap unchanged.",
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
    var = "$isAutodrvC2V12TRIGGERGOVR1"
    if var + " =" not in gtxt:
        toks = "|".join([manifest_name.replace(".", "\\."), pbs_name.replace(".", "\\."),
                         bundle_name.replace(".", "\\."), "job_notifications\\.sh"])
        line = f"    {var} = ($RemotePath -match '^{re.escape(run_dir)}/(?:preflight_package49_authorization\\.py|{toks})$')\n"
        anchor = "$isAutodrvC2V11STOPACCR5 = ($RemotePath"
        if anchor in gtxt:
            gtxt = gtxt.replace(anchor, line + anchor, 1)
        else:
            raise RuntimeError("Guard R5 anchor not found")
        needle = "$isAutodrvC2V11STOPACCR5 -or"
        if needle in gtxt:
            gtxt = gtxt.replace(needle, f"{var} -or $isAutodrvC2V11STOPACCR5 -or", 1)
        else:
            raise RuntimeError("Guard R5 OR condition not found")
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

    diff = {"schema": "V1_2_TRIGGER_GOVERNED_R1_CONFIG_DIFF_V1", "date": "2027-01-01",
            "base": str(src_path.relative_to(ROOT)).replace("\\", "/"), "base_sha256": sha(src_path), "diffs": []}
    def walk(a, b, prefix=""):
        for k in sorted(set(a) | set(b)):
            p = f"{prefix}.{k}" if prefix else k
            if k not in a:
                diff["diffs"].append({"path": p, "first": b[k], "second": "<absent>"})
            elif k not in b:
                diff["diffs"].append({"path": p, "first": "<absent>", "second": a[k]})
            elif isinstance(a[k], dict) and isinstance(b[k], dict):
                walk(a[k], b[k], p)
            elif a[k] != b[k]:
                diff["diffs"].append({"path": p, "first": a[k], "second": b[k]})
    walk(cfg, src_cfg)
    diffp = HERE / "V1_2_TRIGGER_GOVERNED_R1_CONFIG_DIFF_20270101.json"
    diffp.write_text(json.dumps(diff, indent=2) + "\n", encoding="utf-8", newline="\n")
    out_json = HERE / "V1_2_TRIGGER_GOVERNED_R1_BUILD_20270101.json"
    out_json.write_text(json.dumps({
        "schema": "V1_2_TRIGGER_GOVERNED_R1_BUILD_20270101_V1",
        "source_job": "1432719.mmaster02",
        "resume_cycle": 19,
        "accepted_attempt": acc[-1].get("attempt_id"),
        "accepted_u2_mm": acc[-1].get("u2_end_mm"),
        "accepted_rf2_kN": acc[-1].get("rf2_end_kN"),
        "resume_mesh_elements": acc[-1].get("elems"),
        "source_checkpoint_status": cp.get("status"),
        "preserve_dir": str(preserve.relative_to(ROOT)).replace("\\", "/"),
        "preserve_checkpoint_sha256": sha(preserve / "checkpoint.json"),
        "preserve_full_history_sha256": sha(preserve / "full_history.json"),
        "source_shas": {
            "autonomous_driver_v1.py": sha(HERE / "autonomous_driver_v1.py"),
            "autonomous_driver_abaqus.py": sha(HERE / "autonomous_driver_abaqus.py"),
            "live_odb_metrics_producer.py": sha(HERE / "live_odb_metrics_producer.py"),
        },
        "config_path": str(dst.relative_to(ROOT)).replace("\\", "/"),
        "config_sha256": sha(dst),
        "config_diff_path": str(diffp.relative_to(ROOT)).replace("\\", "/"),
        "config_diff_sha256": sha(diffp),
        "job_name": job_name, "contract_id": contract_id, "run_dir": run_dir, "out_dir": out_dir,
        "manifest_name": manifest_name, "manifest_sha256": built["manifest_sha256"],
        "pbs_name": pbs_name, "pbs_sha256": built["pbs_sha256"],
        "bundle_name": bundle_name, "bundle_sha256": built["bundle_sha256"],
        "command_sha256": built["command_sha256"], "notif_sha256": built["notif_sha256"],
        "step0_inherited": {"from": "1432697_r2_same_run_dir_lineage", "elems": 6371, "q4": 4995, "t3": 1376, "nodes": 5956},
        "resume_mesh_note": "Resumes from preserved accepted cycle19 donor/mesh; current enlarged 18923-element mesh preserved; no further enlargement unless headroom audit fails.",
        "assertion": {"pass": True, "checkpoint_accepted_cycles": cp.get("accepted_cycles"),
                      "target_cycle": 19, "explicit_resume_from_accepted_cycle": 19,
                      "same_run_dir_lineage_inherited": True},
    }, indent=2) + "\n", encoding="utf-8", newline="\n")
    print("C2_V12_R1_BUILT:", job_name, "cfg=", sha(dst), "man=", built["manifest_sha256"],
          "pbs=", built["pbs_sha256"], "bun=", built["bundle_sha256"], "diff=", len(diff["diffs"]))


if __name__ == "__main__":
    main()
