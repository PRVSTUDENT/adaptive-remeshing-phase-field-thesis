#!/usr/bin/env python3
"""Complete positive & negative production-integration + literal PBS verify-datacheck CLI suite for P0 V3 & V10R3 (P0-V3-INTEGRATION-01)."""
from __future__ import annotations

import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
V2_RES = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
P0V3_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3"
CAND_V3 = V2_RES / "controller_p0_case1_candidate_v3"
LIVE_HPC = REPO_ROOT / "scripts/hpc"


def _sha256_upper(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_live_v10r2_rejects_unapproved_v3_draft():
    live_tr = _load_mod("live_tr_v10r2_check", V2_RES / "controller_p0_case1_candidate_v2/exp_v5_g0_patch_trust_root.py")
    dc_m = P0V3_DIR / "dc/M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST.json"
    batch = json.loads(dc_m.read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="Unknown or missing EXP_V5 G0 contract"):
        live_tr.validate_g0_manifest(batch, batch["files"], batch["jobs"][0], dc_m)


def test_v10r3_guarded_ssh_ast_allowlist_and_summary_hash_binding():
    for ps1 in (CAND_V3 / "Invoke-GuardedSsh.ps1", LIVE_HPC / "Submit-Mode1Batch.ps1", LIVE_HPC / "Invoke-Mode1Execution.ps1"):
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"$errs=$null; [System.Management.Automation.Language.Parser]::ParseFile('{ps1}',[ref]$null,[ref]$errs)|Out-Null; exit $errs.Count"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r.returncode == 0, f"PS1 AST errors in {ps1}: {r.stderr}"

    txt = (CAND_V3 / "Invoke-GuardedSsh.ps1").read_text(encoding="utf-8")
    m_dc = re.search(r"\$isP0C1V3DcUpload\s*=\s*\(\$RemotePath\s*-match\s*'([^']+)'\)", txt)
    m_sv = re.search(r"\$isP0C1V3SolveUpload\s*=\s*\(\$RemotePath\s*-match\s*'([^']+)'\)", txt)
    assert m_dc is not None and m_sv is not None
    assert re.match(m_dc.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/cb_obstacle_v1.txt")
    assert re.match(m_sv.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve/g0_stage1_terminal_receipt.json")
    assert not re.match(m_dc.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/evil.sh")
    assert not re.match(m_sv.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve/submit_PK_C1_C00_EXP5R1_DONOR_V2.pbs")


def test_p0_v3_integration_01_full_positive_and_negative_production_lifecycle():
    """P0-V3-INTEGRATION-01: Full positive & negative Stage-1 -> Stage-2 production lifecycle for P0 V3 & V10R3:
      1. Actual Stage-1 DC preflight.check(payload) -> BOOTSTRAP_READY.
      2. Actual gate.prepare -> gate.reserve -> Submit-Mode1Batch.ps1 (exercising >8KB cb_obstacle_v1.txt -UploadFile).
      3. Duplicate Stage-1 reservation rejection.
      4. Literal bash run-watchdog & verify-datacheck parsed directly from submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs
         executed against real n2_execution_guard.py -> PKG312_R2_N2_DATACHECK_RECEIPT_V1 (passed=true).
      5. Foreign G0 R1 receipt rejected by BOTH Stage-2 pf.check & tr.assert_g0_dependency_ready.
      6. Actual gate.record_g0_stage1_outcome -> G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3, plus replay rejection.
      7. Delete local Windows harvest DAT copy + stage unchanged V3 receipt -> Stage-2 pf.check(payload) -> PASS.
      8. Actual gate.prepare -> gate.reserve -> Submit-Mode1Batch.ps1 for Stage-2 SOLVE + duplicate rejection.
    """
    with tempfile.TemporaryDirectory() as td:
        troot = Path(td)
        hpc_dir = troot / "scripts/hpc"
        shutil.copytree(LIVE_HPC, hpc_dir)
        shutil.copy2(CAND_V3 / "exp_v5_g0_patch_trust_root.py", hpc_dir / "exp_v5_g0_patch_trust_root.py")
        shutil.copy2(CAND_V3 / "preflight_package49_authorization.py", hpc_dir / "preflight_package49_authorization.py")

        tp0 = troot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3"
        shutil.copytree(P0V3_DIR, tp0)
        (troot / "project_coordination").mkdir(parents=True, exist_ok=True)

        if str(hpc_dir) not in sys.path:
            sys.path.insert(0, str(hpc_dir))
        tr = _load_mod("p0_v3_i01_tr", hpc_dir / "exp_v5_g0_patch_trust_root.py")
        gate = _load_mod("p0_v3_i01_gate", hpc_dir / "mode1_execution_gate.py")
        pf = _load_mod("p0_v3_i01_pf", hpc_dir / "preflight_package49_authorization.py")

        tdc_man = tp0 / "dc/M1_P0_C1_C00_EXP5R1_DONOR_V3_DC_MANIFEST.json"
        tsv_man = tp0 / "solve/M1_P0_C1_C00_EXP5R1_DONOR_V3_MANIFEST.json"
        dc_batch = json.loads(tdc_man.read_text(encoding="utf-8"))
        sv_batch = json.loads(tsv_man.read_text(encoding="utf-8"))
        dc_man_sha = _sha256_upper(tdc_man).lower()
        sv_man_sha = _sha256_upper(tsv_man).lower()

        scratch_root = troot / "linux_fs"
        dc_run_fs = scratch_root / "scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc"
        sv_run_fs = scratch_root / "scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_solve"
        dc_run_fs.mkdir(parents=True, exist_ok=True)
        sv_run_fs.mkdir(parents=True, exist_ok=True)
        for src_dir, dst_dir in ((tp0 / "dc", dc_run_fs), (tp0 / "solve", sv_run_fs)):
            for item in src_dir.iterdir():
                if item.is_file():
                    shutil.copy2(item, dst_dir / item.name)

        fake_home = troot / "fake_home"
        cfg_file = fake_home / ".config/adaptive-remeshing/notifications.env"
        cfg_file.parent.mkdir(parents=True, exist_ok=True)
        cfg_file.write_text("TELEGRAM_BOT_TOKEN=mock\nTELEGRAM_CHAT_ID=mock\n", encoding="utf-8")

        ag_dir = troot / ".agents/scripts"
        ag_dir.mkdir(parents=True, exist_ok=True)
        ssh_log = troot / "mock_ssh.log"
        (troot / ".agents/qsub-safety-gate.ps1").write_text('Write-Output \'{"decision":"allow","reason":"mock"}\'\n', encoding="utf-8")
        (ag_dir / "Invoke-GuardedSsh.ps1").write_text(
            "param([string]$RemoteCommand='',[string]$UploadFile='',[string]$RemotePath='')\n"
            "if($UploadFile){\n"
            f"  Add-Content -LiteralPath '{ssh_log}' -Value ('UPLOAD ' + $UploadFile + ' -> ' + $RemotePath)\n"
            "  'GUARDED_UPLOAD_COMPLETE'\n"
            "} else {\n"
            f"  Add-Content -LiteralPath '{ssh_log}' -Value $RemoteCommand\n"
            "  if($RemoteCommand -match '^qsub '){\n"
            "    if($RemoteCommand -match 'DC'){'1499921.mmaster02'}else{'1499922.mmaster02'}\n"
            "  } else { 'OK' }\n"
            "}\n",
            encoding="utf-8",
        )

        class _FakeProc:
            def __init__(self, rc=0, out=""):
                self.returncode = rc
                self.stdout = out
                self.stderr = ""

        real_sub_run = subprocess.run
        real_sub_call = subprocess.call

        def _mock_sub_run(cmd, *args, **kwargs):
            if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "qstat":
                if len(cmd) >= 2 and cmd[1] == "-Qf":
                    return _FakeProc(0, "Queue: entry_imfdfkmq\nqueue_type = Route\nroute_destinations = normal_imfdfkmq\nenabled = True\nstarted = True\n")
                return _FakeProc(0, "Job Id: 1429182.mmaster02\n    job_state = R\n")
            return real_sub_run(cmd, *args, **kwargs)

        def _mock_sub_call(cmd, *args, **kwargs):
            if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == "bash" and cmd[1] == "-n":
                return 0
            return real_sub_call(cmd, *args, **kwargs)

        def _mock_run_shell(body, expected_status=0):
            m = re.search(r"export CAPTURE=([^\n]+)", body)
            if m:
                cap_p = Path(m.group(1).strip())
                if "notify_submitted PREFLIGHT_TEST" in body:
                    cap_p.write_text(
                        "[PREFLIGHT_TEST - SUBMITTED]\n[PREFLIGHT_TEST - STARTED]\n"
                        "[PREFLIGHT_TEST - COMPLETED]\n[PREFLIGHT_TEST - COMPLETED]\n"
                        "[PREFLIGHT_TEST - FAILED]\n[PREFLIGHT_TEST - TERMINATED]\n",
                        encoding="utf-8",
                    )
                elif expected_status == 0:
                    cap_p.write_text("[PREFLIGHT_TEST - COMPLETED]\n", encoding="utf-8")
                elif expected_status == 1:
                    cap_p.write_text("[PREFLIGHT_TEST - FAILED]\n", encoding="utf-8")
                elif expected_status == 143:
                    cap_p.write_text("[PREFLIGHT_TEST - TERMINATED]\n", encoding="utf-8")
                return ""
            return " /opt/intel/ifort"

        orig = (pf._remote_fs_path, pf._stat_mode, pf.subprocess.run, pf.subprocess.call, pf.run_shell, pf.shutil.which, pf.Path.home)
        try:
            pf._remote_fs_path = lambda p: scratch_root / p.lstrip("/")
            pf._stat_mode = lambda p: 0o600
            pf.subprocess.run = _mock_sub_run
            pf.subprocess.call = _mock_sub_call
            pf.run_shell = _mock_run_shell
            pf.shutil.which = lambda name: "/usr/sbin/sendmail" if name == "sendmail" else None
            pf.Path.home = classmethod(lambda cls: fake_home)

            def _payload(man_obj, man_name, man_sha):
                return {
                    "files": man_obj["files"],
                    "manifest_filename": man_name,
                    "manifest_sha256": man_sha,
                    "command_sha256": man_obj["jobs"][0]["command_sha256"],
                    "submission_queue": "entry_imfdfkmq",
                    "batch": copy.deepcopy(man_obj),
                }

            # 1. ACTUAL Stage-1 DC preflight check(payload)
            dc_proof = pf.check(_payload(dc_batch, tdc_man.name, dc_man_sha))
            assert dc_proof["passed"] is True
            assert dc_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V3_DC"]["status"] == "BOOTSTRAP_READY"

            # 2. ACTUAL gate.prepare -> gate.reserve -> Submit-Mode1Batch.ps1
            assert gate.prepare({"manifest_path": str(tdc_man), "preflight": dc_proof}, root=troot) == dc_man_sha
            r1 = gate.reserve(dc_batch["jobs"][0]["command"], root=troot)
            assert str(r1).startswith("RES-M1C3-N2-")
            ps_dc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tdc_man), "-Job", "PK_C1_C00_EXP5R1_DONOR_V3_DC"],
                cwd=str(troot), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
            )
            assert ps_dc.returncode == 0, f"Stage-1 Submit failed: {ps_dc.stdout}\n{ps_dc.stderr}"
            assert "1499921.mmaster02" in ps_dc.stdout
            assert "UPLOAD " in ssh_log.read_text(encoding="utf-8")

            # Duplicate Stage-1 reservation rejection
            with pytest.raises(Exception):
                gate.reserve(dc_batch["jobs"][0]["command"], root=troot)

            # 3. Execute LITERAL run-watchdog & verify-datacheck parsed from submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs
            pbs_lines = (tp0 / "dc/submit_PK_C1_C00_EXP5R1_DONOR_V3_DC.pbs").read_text(encoding="utf-8").splitlines()
            rw_line = next(ln for ln in pbs_lines if "n2_execution_guard.py" in ln and " run-watchdog " in ln)
            vd_line = next(ln for ln in pbs_lines if "n2_execution_guard.py" in ln and " verify-datacheck " in ln)

            pbs_id = "1499921.mmaster02"
            dc_job = "PK_C1_C00_EXP5R1_DONOR_V3_DC"
            att_id = f"pk_c1_c00_exp5r1_donor_v3_dc_{pbs_id}"
            att_dir = dc_run_fs / "attempts" / att_id
            att_dir.mkdir(parents=True, exist_ok=True)
            inp_name = "PK_C1_C00_EXP5R1_DONOR_V3.inp"
            uel_name = "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"
            shutil.copy2(dc_run_fs / inp_name, att_dir / inp_name)
            shutil.copy2(dc_run_fs / uel_name, att_dir / uel_name)

            bind_p = dc_run_fs / "M1_G0_DC_BINDING.json"
            bind_p.write_text(json.dumps({
                "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V3-DC-0001",
                "controller_reservation_id": r1,
                "manifest_sha256": dc_man_sha.upper(),
                "job_id": dc_job,
                "dc_job": dc_job,
                "inp_sha256": _sha256_upper(att_dir / inp_name),
                "uel_sha256": _sha256_upper(att_dir / uel_name),
            }), encoding="utf-8")
            shutil.copy2(bind_p, att_dir / "M1_G0_DC_BINDING.json")

            mock_abq = att_dir / "mock_abq_v3.py"
            mock_abq.write_text(
                "from pathlib import Path\n"
                f"Path('{dc_job}.dat').write_text('Abaqus 2023\\n   EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3\\n   ANALYSIS DATACHECK COMPLETE\\n', encoding='utf-8')\n"
                f"Path('{dc_job}.msg').write_text('Abaqus 2023\\nFor use by TU Bergakademie Freiberg\\n', encoding='utf-8')\n"
                "print('Checked out license from Flexnet server license4.imfd.tu-freiberg.de.')\n"
                f"print('Abaqus JOB {dc_job} COMPLETED')\n",
                encoding="utf-8",
            )
            vars_map = {
                "${RUN_DIR}": str(dc_run_fs),
                "${ATTEMPT_DIR}": str(att_dir),
                "${ATTEMPT_ID}": att_id,
                "${PBS_JOBID:-manual}": pbs_id,
                "${G0_MAN_SHA}": dc_man_sha.upper(),
            }

            def _expand(ln: str):
                clean = ln.split("||")[0].strip()
                for k, v in vars_map.items():
                    clean = clean.replace(k, v)
                toks = shlex.split(clean, posix=True)
                assert toks[0] == "python3"
                return [sys.executable] + toks[1:]

            rw_cmd = _expand(rw_line)
            rw_cmd = rw_cmd[: rw_cmd.index("--") + 1] + [sys.executable, str(mock_abq)]
            assert real_sub_run(rw_cmd, cwd=str(att_dir), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False).returncode == 0
            shutil.copy2(att_dir / f"{dc_job}.dat", dc_run_fs / f"{dc_job}.dat")

            vd_cmd = _expand(vd_line)
            r_vd = real_sub_run(vd_cmd, cwd=str(att_dir), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
            assert r_vd.returncode == 0, f"Literal V3 verify-datacheck failed: {r_vd.stderr}"

            guard_rcpt = att_dir / "G0_EXP5_DATACHECK_RECEIPT.json"
            assert json.loads(guard_rcpt.read_text(encoding="utf-8"))["passed"] is True
            sched_p = att_dir / f"qstat_{pbs_id}.json"
            sched_p.write_text(json.dumps({"Job_Id": pbs_id, "Job_Name": dc_job, "job_state": "F", "Exit_status": 0, "Output_Path": f"/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/submit_{dc_job}.log"}), encoding="utf-8")
            notif_p = att_dir / f"submit_{dc_job}.log"
            notif_p.write_text(f"PBS_JOBID={pbs_id}\n{dc_job}_FINISHED\n", encoding="utf-8")
            win_harvest_dat = troot / "win_harvest" / f"{dc_job}.dat"
            win_harvest_dat.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(att_dir / f"{dc_job}.dat", win_harvest_dat)

            # 4. Foreign G0 R1 receipt MUST fail Stage-2 preflight
            g0_foreign = REPO_ROOT / "project_coordination/g0_stage1_terminal_receipt.json"
            shutil.copy2(g0_foreign, sv_run_fs / "g0_stage1_terminal_receipt.json")
            with pytest.raises(Exception):
                pf.check(_payload(sv_batch, tsv_man.name, sv_man_sha))
            (sv_run_fs / "g0_stage1_terminal_receipt.json").unlink()

            # 5. ACTUAL record_g0_stage1_outcome -> G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3 + replay rejection
            rcpt_out = troot / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json"
            rec = gate.record_g0_stage1_outcome(
                tdc_man, pbs_job_id=pbs_id, exit_status=0,
                dat_path=win_harvest_dat,
                scheduler_terminal_path=sched_p,
                exec_record_path=att_dir / f"{dc_job}_exec_record.json",
                notification_evidence_path=notif_p,
                dc_guard_receipt_path=guard_rcpt,
                receipt_out_path=rcpt_out,
                root=troot,
            )
            assert rec["schema"] == "G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3"
            with pytest.raises(Exception):
                gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id=pbs_id, exit_status=0, dat_path=win_harvest_dat,
                    scheduler_terminal_path=sched_p, exec_record_path=att_dir / f"{dc_job}_exec_record.json",
                    notification_evidence_path=notif_p, dc_guard_receipt_path=guard_rcpt, receipt_out_path=rcpt_out, root=troot,
                )

            # Delete local Windows DAT copy + stage V3 receipt to Stage-2 remote dir
            win_harvest_dat.unlink()
            shutil.copy2(rcpt_out, sv_run_fs / "g0_stage1_terminal_receipt.json")

            # 6. ACTUAL Stage-2 preflight.check(payload) -> PASS
            sv_proof = pf.check(_payload(sv_batch, tsv_man.name, sv_man_sha))
            assert sv_proof["passed"] is True
            assert sv_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V3"]["status"] == "PASS"
            assert sv_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V3"]["receipt_sha256"] == rec["receipt_sha256"]

            # 7. ACTUAL gate.prepare -> gate.reserve -> Submit-Mode1Batch.ps1 for Stage-2 SOLVE + duplicate rejection
            assert gate.prepare({"manifest_path": str(tsv_man), "preflight": sv_proof}, root=troot) == sv_man_sha
            r2 = gate.reserve(sv_batch["jobs"][0]["command"], root=troot)
            assert str(r2).startswith("RES-M1C3-N2-")
            ps_sv = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tsv_man), "-Job", "PK_C1_C00_EXP5R1_DONOR_V3"],
                cwd=str(troot), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
            )
            assert ps_sv.returncode == 0, f"Stage-2 Submit failed: {ps_sv.stdout}\n{ps_sv.stderr}"
            assert "1499922.mmaster02" in ps_sv.stdout
            with pytest.raises(Exception):
                gate.reserve(sv_batch["jobs"][0]["command"], root=troot)

            # 8. Foreign G0 R1 receipt in ledger MUST also fail assert_g0_dependency_ready
            with pytest.raises(ValueError, match="contract_id mismatch"):
                tr.assert_g0_dependency_ready(sv_batch, {"g0_exp5_reservations": {}, "g0_exp5_stage1_dc": {dc_job: json.loads(g0_foreign.read_text(encoding="utf-8"))}})

            proof_p = V2_RES / "P0_V3_INTEGRATION_01_PROOF.json"
            proof_p.write_text(json.dumps({
                "schema": "P0_V3_INTEGRATION_01_PROOF_V1",
                "candidate_version": "V10R3",
                "stage1_preflight_passed": dc_proof["passed"],
                "stage1_datacheck_status": dc_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V3_DC"]["status"],
                "stage1_controller_reservation": r1,
                "literal_pbs_verify_datacheck_executed": True,
                "stage1_v3_receipt_digest": rec["receipt_sha256"],
                "windows_harvest_deleted_before_stage2_preflight": True,
                "stage2_preflight_passed": sv_proof["passed"],
                "stage2_datacheck_status": sv_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V3"]["status"],
                "stage2_controller_reservation": r2,
                "foreign_replay_and_duplicate_rejections": True,
            }, indent=2) + "\n", encoding="utf-8")
        finally:
            (pf._remote_fs_path, pf._stat_mode, pf.subprocess.run, pf.subprocess.call, pf.run_shell, pf.shutil.which, pf.Path.home) = orig
