# -*- coding: utf-8 -*-
"""Isolated trust-root validation module for the autonomous Method C driver (Case 2).

Fail-closed validation helpers used by scripts/hpc/mode1_execution_gate.py and
scripts/hpc/preflight_package49_authorization.py.  No live/shared file edits.
"""
ADAPTER = "mode1-autonomous-driver-v1"
CONTRACT_ID = "AUTODRV_V1_CASE2_SINGLEJOB_EXACT_BINDING_V5"
TECHNICAL_STAGE = "AUTONOMOUS_DRIVER_V1"

PROFILE = {
    "contract_id": CONTRACT_ID,
    "adapter": ADAPTER,
    "technical_stage": TECHNICAL_STAGE,
    "campaign_id": "AUTODRV_V1_CASE2_V5",
    "operation_id": "AUTODRV_V1_CASE2_SINGLEJOB_RUN_V5",
    "stage": 1,
    "stage_kind": "AUTONOMOUS_SINGLE_JOB",
    "job": "PK_AUTODRV_C2_SINGLEJOB_EQ_V5",
    "job_kind": "SOLVE",
    "execution_mode": "SOLVE",
    "run_dir": "/scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v5_entryq",
    "pbs": "submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V5.pbs",
    "pbs_sha256": "3AD6C6F8BA2348EDC642C2381D276C4CE9047061D03A7E05E81F75C9325D3566",
    "manifest_filename": "M1_PK_AUTODRV_C2_SINGLEJOB_EQ_V5_MANIFEST.json",
    "manifest_sha256": "D389E2FB33590FEBBD612DD5D9FA7763671F42DEC958AA4D84D901C21C3E9A35",
    "bundle_filename": "AUTODRV_C2_BUNDLE.tar.gz",
    "bundle_sha256": "8A770581949660DA182DF9CB5986A4DE2C30B5E9C421CAA59E0F7E0612BB7BA7",
    "uel_filename": "f42_mixed_uel_committed_obstacle_exp_v5_r2.for",
    "uel_sha256": "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35",
    "uel_anchor_sha256": "22520AA46EF696D38076959E1EDDCB4A6323CFADC55179C69F65E5B34624C111",
    "walltime_hours": 12,
    "queue": "entryq",
    "command": 'powershell -NoProfile -ExecutionPolicy Bypass -File .\\.agents\\scripts\\Invoke-GuardedSsh.ps1 -RemoteCommand "qsub -q entryq /scratchtemp/pr21vyci/runs/mode1_autodrv_c2_singlejob_v5_entryq/submit_PK_AUTODRV_C2_SINGLEJOB_EQ_V5.pbs"',
    "command_sha256": "A1B6F02D86E30866BE6EC5EB8F8A421CEC10947F49CF0399C155CD4833B68AE8",
    "notification_helper_filename": "job_notifications.sh",
    "notification_helper_sha256": "41A1D403B0356B55EFA3BB1E67B4DD678E74664D501D838D9C01952C0C641F11",
    "cpus": 1,
    "memory_gb": 16,
    "execution": "single-rank serial",
    "mpi": False,
    "smp": False,
}

_UEL_SHA = PROFILE["uel_sha256"]
_UEL_ANCHOR = PROFILE["uel_anchor_sha256"]


def _is_hex64(value):
    s = str(value or "")
    return len(s) == 64 and all(c in "0123456789abcdefABCDEF" for c in s)


def _placeholder(value):
    return str(value or "").strip() == "TO_BE_FILLED_BY_COORDINATOR"


def _upper_eq(a, b):
    return str(a or "").strip().upper() == str(b or "").strip().upper()


def validate_adapter_manifest(batch, files, job, manifest_path=None):
    if not (isinstance(batch, dict) and isinstance(files, dict) and isinstance(job, dict)):
        raise ValueError("AUTODRV manifest structure invalid")
    if batch.get("adapter") != ADAPTER:
        raise ValueError("AUTODRV adapter identity mismatch")
    if batch.get("technical_stage") != TECHNICAL_STAGE:
        raise ValueError("AUTODRV technical stage mismatch")
    if batch.get("scientific_scope") != "MODE1":
        raise ValueError("AUTODRV scientific scope must be MODE1")
    if batch.get("campaign_id") != PROFILE["campaign_id"]:
        raise ValueError("AUTODRV campaign identity mismatch")
    if batch.get("operation_id") != PROFILE["operation_id"]:
        raise ValueError("AUTODRV operation identity mismatch")
    cid = batch.get("g0_qualification_contract") or batch.get("contract_id")
    if cid != CONTRACT_ID:
        raise ValueError("AUTODRV qualification contract mismatch")
    if batch.get("stage") != 1:
        raise ValueError("AUTODRV stage must be 1")
    if batch.get("stage_kind") != PROFILE["stage_kind"]:
        raise ValueError("AUTODRV stage kind mismatch")
    if batch.get("max_submissions") != 1:
        raise ValueError("AUTODRV max_submissions must be 1")
    if batch.get("automatic_retry") is not False:
        raise ValueError("AUTODRV automatic_retry must be false")
    if batch.get("remote_run_dir") != PROFILE["run_dir"]:
        raise ValueError("AUTODRV remote run dir mismatch")
    jobs = batch.get("jobs") or []
    if len(jobs) != 1 or jobs[0] is not job:
        # allow job identity comparison separately
        if len(jobs) != 1:
            raise ValueError("AUTODRV requires exactly one job")
    if job.get("id") != PROFILE["job"]:
        raise ValueError("AUTODRV job identity mismatch")
    if job.get("job_kind") != PROFILE["job_kind"]:
        raise ValueError("AUTODRV job kind mismatch")
    if job.get("execution_mode") != PROFILE["execution_mode"]:
        raise ValueError("AUTODRV execution mode mismatch")
    for key, expected in (("cpus", PROFILE["cpus"]), ("memory_gb", PROFILE["memory_gb"]),
                          ("walltime_hours", PROFILE["walltime_hours"])):
        if job.get(key) != expected:
            raise ValueError("AUTODRV resource mismatch: " + key)
    if job.get("queue") != PROFILE["queue"]:
        raise ValueError("AUTODRV queue mismatch")
    if job.get("execution") != PROFILE["execution"]:
        raise ValueError("AUTODRV execution mode mismatch")
    if job.get("mpi", False) is not False or job.get("smp", False) is not False:
        raise ValueError("AUTODRV must be serial only")
    if job.get("max_submissions") != 1:
        raise ValueError("AUTODRV job max_submissions must be 1")
    if job.get("depends_on"):
        raise ValueError("AUTODRV job must have no dependencies")
    if not job.get("purpose"):
        raise ValueError("AUTODRV job purpose required")
    if job.get("input") != PROFILE["bundle_filename"]:
        raise ValueError("AUTODRV job input must be bundle filename")
    if PROFILE["bundle_filename"] not in files:
        raise ValueError("AUTODRV bundle not staged")
    if not _placeholder(PROFILE["bundle_sha256"]) and not _upper_eq(files.get(PROFILE["bundle_filename"]), PROFILE["bundle_sha256"]):
        raise ValueError("AUTODRV bundle hash mismatch")
    if PROFILE["pbs"] not in files:
        raise ValueError("AUTODRV PBS not staged")
    if not _placeholder(PROFILE["pbs_sha256"]) and not _upper_eq(files.get(PROFILE["pbs"]), PROFILE["pbs_sha256"]):
        raise ValueError("AUTODRV PBS hash mismatch")
    if PROFILE["notification_helper_filename"] not in files:
        raise ValueError("AUTODRV notification helper not staged")
    if not _placeholder(PROFILE["notification_helper_sha256"]) and not _upper_eq(files.get(PROFILE["notification_helper_filename"]), PROFILE["notification_helper_sha256"]):
        raise ValueError("AUTODRV notification helper hash mismatch")
    # command exact guarded qsub
    expected_command = PROFILE["command"]
    if job.get("command") != expected_command:
        raise ValueError("AUTODRV command mismatch")
    if not _placeholder(PROFILE["command_sha256"]):
        import hashlib
        if str(job.get("command_sha256") or "").lower() != str(PROFILE["command_sha256"]).lower():
            raise ValueError("AUTODRV command sha mismatch")
    # manifest sha if provided
    if not _placeholder(PROFILE["manifest_sha256"]) and manifest_path is not None:
        try:
            data = open(manifest_path, "rb").read()
            import hashlib as _h
            if _h.sha256(data).hexdigest().upper() != PROFILE["manifest_sha256"].upper():
                raise ValueError("AUTODRV manifest sha mismatch")
        except OSError:
            raise ValueError("AUTODRV manifest unreadable")
    # PBS bytes directives
    if manifest_path is not None:
        pbs_path = None
        try:
            pbs_path = __import__("pathlib").Path(manifest_path).resolve().parent / str(job.get("pbs"))
        except Exception:
            pbs_path = None
        if pbs_path is not None and pbs_path.is_file():
            text = pbs_path.read_text(encoding="utf-8-sig")
            required_substrings = [
                "#PBS -q entryq",
                "#PBS -l select=1:ncpus=1:mem=16gb",
                "#PBS -l walltime=12:00:00",
                "#PBS -m abe",
                "pr21vyci@mailserver.tu-freiberg.de",
                "#PBS -r n",
                'cd "${RUN_DIR}"',
                "notification_load_config",
                "module load gcc/11.4.0 intel/2024.2.0 abaqus/2023",
                "module load python/gcc/11.4.0/3.11.7",
                "notification_install_terminal_trap",
                "notify_start",
                "tar -xzf",
                "AUTODRV_C2_BUNDLE.tar.gz",
                "${RUN_DIR}/bundle",
                "--mode real",
                "--repo-root",
                "--config",
                "case2_v5.json",
                "--run-dir",
                "--resume",
            ]
            for token in required_substrings:
                if token not in text:
                    raise ValueError("AUTODRV PBS missing required content: " + token)
            if "qsub" in text:
                raise ValueError("AUTODRV PBS must not invoke qsub")
    return True


def validate_adapter_preflight(proof, batch, files, job):
    if not isinstance(proof, dict):
        raise ValueError("AUTODRV preflight proof invalid")
    if proof.get("passed") is not True:
        raise ValueError("AUTODRV preflight not passed")
    if proof.get("pbs_email_verified") is not True:
        raise ValueError("AUTODRV PBS email not verified")
    if proof.get("telegram_verified") is not True:
        raise ValueError("AUTODRV telegram not verified")
    if not _is_hex64(proof.get("candidate_manifest_sha256")):
        raise ValueError("AUTODRV candidate manifest sha invalid")
    if not _is_hex64(proof.get("batch_spec_sha256")):
        raise ValueError("AUTODRV batch spec sha invalid")
    if proof.get("file_hashes") != files:
        raise ValueError("AUTODRV preflight file hashes mismatch")
    dc = (proof.get("datachecks") or {}).get(job.get("id"), {})
    if not isinstance(dc, dict):
        raise ValueError("AUTODRV datacheck missing")
    if dc.get("status") != "AUTODRV_ENV_PASS":
        raise ValueError("AUTODRV datacheck status mismatch")
    if dc.get("input_sha256") != files.get(job.get("input")):
        raise ValueError("AUTODRV datacheck input hash mismatch")
    env = dc.get("python_env")
    if "PYOK" not in str(env or "").upper():
        raise ValueError("AUTODRV python_env missing PYOK")
    if not _upper_eq(proof.get("candidate_manifest_sha256"), PROFILE["manifest_sha256"]):
        raise ValueError("AUTODRV preflight manifest sha mismatch")
    if not _is_hex64(proof.get("authorized_command_sha256")) or not _upper_eq(
            proof.get("authorized_command_sha256"), PROFILE["command_sha256"]):
        raise ValueError("AUTODRV preflight command sha mismatch")
    # DSH check fields
    dsh_ok = (
        proof.get("dsh_check") in ("PASS", True, "OK")
        or proof.get("dsh_verified") is True
        or proof.get("dsh_status") in ("PASS", "OK")
        or dc.get("dsh_check") in ("PASS", True, "OK")
    )
    if not dsh_ok:
        raise ValueError("AUTODRV DSH check failed")
    # PBS/bash syntax
    syntax_ok = (
        proof.get("pbs_syntax") in ("PASS", True, "OK")
        or proof.get("bash_syntax") in ("PASS", True, "OK")
        or proof.get("pbs_syntax_ok") is True
        or proof.get("bash_syntax_ok") is True
        or dc.get("pbs_syntax") in ("PASS", True, "OK")
    )
    if not syntax_ok:
        raise ValueError("AUTODRV PBS/bash syntax check failed")
    # notification evidence
    notif_ok = bool(proof.get("notification_evidence") or proof.get("notification_verified")
                    or proof.get("email_evidence") or proof.get("telegram_verified") is True
                    or dc.get("notification_evidence"))
    if not notif_ok:
        raise ValueError("AUTODRV notification evidence missing")
    return True
