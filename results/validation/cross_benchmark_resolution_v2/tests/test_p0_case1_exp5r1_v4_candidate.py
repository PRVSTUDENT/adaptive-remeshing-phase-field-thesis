#!/usr/bin/env python3
"""Production integration & pre-reservation staging failure-safety regression suite for P0 V4 SOLVE + V10R4."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
V2_RES = REPO_ROOT / "results/validation/cross_benchmark_resolution_v2"
P0V4_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4"
V3_DC_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3/dc"
CAND_V4 = V2_RES / "controller_p0_case1_candidate_v4"
LIVE_HPC = REPO_ROOT / "scripts/hpc"


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_live_v10r3_rejects_unapproved_v4_draft():
    live_tr = _load_mod("live_tr_v10r3_check", LIVE_HPC / "exp_v5_g0_patch_trust_root.py")
    m = json.loads((P0V4_DIR / "solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json").read_text(encoding="utf-8"))
    with pytest.raises(ValueError, match="Unknown or missing EXP_V5 G0 contract"):
        live_tr.validate_g0_manifest(m, m["files"], m["jobs"][0], P0V4_DIR / "solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json")


def test_v10r4_ps1_ast_and_allowlist():
    for ps1 in (CAND_V4 / "Submit-Mode1Batch.ps1", CAND_V4 / "Invoke-GuardedSsh.ps1", LIVE_HPC / "Invoke-Mode1Execution.ps1"):
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             f"$errs=$null; [System.Management.Automation.Language.Parser]::ParseFile('{ps1}',[ref]$null,[ref]$errs)|Out-Null; exit $errs.Count"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r.returncode == 0, f"PS1 AST error in {ps1}: {r.stderr}"
    txt = (CAND_V4 / "Invoke-GuardedSsh.ps1").read_text(encoding="utf-8")
    m = re.search(r"\$isP0C1V4SolveUpload\s*=\s*\(\$RemotePath\s*-match\s*'([^']+)'\)", txt)
    assert m is not None
    assert re.match(m.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve/cb_obstacle_v1.txt")
    assert re.match(m.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve/g0_stage1_terminal_receipt.json")
    assert not re.match(m.group(1), "/scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve/evil.sh")


def test_v10r4_staging_runs_before_reservation_and_positive_stage2_with_real_1429325_receipt():
    """Verify TWO critical invariants end-to-end:
      1. If cb_obstacle_v1.txt staging fails (simulating Windows CreateProcess / SCP failure),
         Submit-Mode1Batch.ps1 aborts BEFORE qsub-safety-gate.ps1 runs, leaving reservations UNCONSUMED!
      2. Positive Stage-2 SOLVE flow using the REAL authenticated 1429325.mmaster02 Stage-1 terminal
         receipt (project_coordination/p0_c1_v3_stage1_terminal_receipt.json) passes actual
         preflight.check(payload), batches the 5 small cb_* files into ONE atomic SSH call + 1
         -UploadFile call, passes qsub-safety-gate, submits once, and blocks duplicate reservation.
    """
    real_rcpt = json.loads((REPO_ROOT / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json").read_text(encoding="utf-8"))
    assert real_rcpt["pbs_job_id"] == "1429325.mmaster02"

    with tempfile.TemporaryDirectory() as td:
        troot = Path(td)
        hpc_dir = troot / "scripts/hpc"
        shutil.copytree(LIVE_HPC, hpc_dir)
        for fn in ("Submit-Mode1Batch.ps1", "exp_v5_g0_patch_trust_root.py", "preflight_package49_authorization.py"):
            shutil.copy2(CAND_V4 / fn, hpc_dir / fn)

        tp4 = troot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4"
        shutil.copytree(P0V4_DIR, tp4)
        tp3_dc = troot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3/dc"
        shutil.copytree(V3_DC_DIR, tp3_dc)
        (troot / "project_coordination").mkdir(parents=True, exist_ok=True)
        shutil.copy2(REPO_ROOT / "project_coordination/MODE1_BATCH_SUBMISSIONS.json", troot / "project_coordination/MODE1_BATCH_SUBMISSIONS.json")
        shutil.copy2(REPO_ROOT / "project_coordination/MODE1_EXECUTION_LEDGER.json", troot / "project_coordination/MODE1_EXECUTION_LEDGER.json")

        # Stage real 1429325 remote artifacts into mock scratch_root matching p0_c1_v3_stage1_terminal_receipt.json
        scratch_root = troot / "linux_fs"
        dc_att = scratch_root / "scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/attempts/pk_c1_c00_exp5r1_donor_v3_dc_1429325.mmaster02"
        dc_att.mkdir(parents=True, exist_ok=True)
        ev1429325 = V2_RES / "native_p0_c1_1429325_dc_evidence"
        shutil.copy2(ev1429325 / "PK_C1_C00_EXP5R1_DONOR_V3_DC.dat", dc_att / "PK_C1_C00_EXP5R1_DONOR_V3_DC.dat")
        shutil.copy2(ev1429325 / "G0_EXP5_DATACHECK_RECEIPT.json", dc_att / "G0_EXP5_DATACHECK_RECEIPT.json")

        sv_run_fs = scratch_root / "scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v4_solve"
        sv_run_fs.mkdir(parents=True, exist_ok=True)
        for item in (tp4 / "solve").iterdir():
            if item.is_file():
                shutil.copy2(item, sv_run_fs / item.name)
        shutil.copy2(REPO_ROOT / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json", sv_run_fs / "g0_stage1_terminal_receipt.json")

        fake_home = troot / "fake_home"
        cfg = fake_home / ".config/adaptive-remeshing/notifications.env"
        cfg.parent.mkdir(parents=True, exist_ok=True)
        cfg.write_text("TELEGRAM_BOT_TOKEN=mock\nTELEGRAM_CHAT_ID=mock\n", encoding="utf-8")

        ag_dir = troot / ".agents/scripts"
        ag_dir.mkdir(parents=True, exist_ok=True)
        gate_called_log = troot / "gate_called.log"
        ssh_log = troot / "ssh.log"
        (troot / ".agents/qsub-safety-gate.ps1").write_text(
            f"Add-Content -LiteralPath '{gate_called_log}' -Value 'GATE_CALLED'; Write-Output '{{\"decision\":\"allow\",\"reason\":\"mock\"}}'\n",
            encoding="utf-8",
        )
        # Case A: Fail UploadFile to verify reservation gate is NEVER called on staging failure
        (ag_dir / "Invoke-GuardedSsh.ps1").write_text(
            "param([string]$RemoteCommand='',[string]$UploadFile='',[string]$RemotePath='')\n"
            "if($UploadFile){ exit 99 }\n"
            "Write-Output 'OK'\n",
            encoding="utf-8",
        )
        tsv_man = tp4 / "solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json"
        r_fail = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
             str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tsv_man), "-Job", "PK_C1_C00_EXP5R1_DONOR_V4"],
            cwd=str(troot), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r_fail.returncode != 0
        assert not gate_called_log.exists(), "BUG: qsub-safety-gate was called despite pre-reservation staging failure!"

        # Case B: Positive full Stage-2 flow with real 1429325 receipt!
        (ag_dir / "Invoke-GuardedSsh.ps1").write_text(
            "param([string]$RemoteCommand='',[string]$UploadFile='',[string]$RemotePath='')\n"
            "if($UploadFile){\n"
            f"  Add-Content -LiteralPath '{ssh_log}' -Value ('UPLOAD ' + $RemotePath)\n"
            "  Write-Output 'GUARDED_UPLOAD_COMPLETE'\n"
            "} else {\n"
            f"  Add-Content -LiteralPath '{ssh_log}' -Value ('CMD ' + $RemoteCommand.Substring(0, [Math]::Min(60, $RemoteCommand.Length)))\n"
            "  if($RemoteCommand -match '^qsub '){ Write-Output '1499931.mmaster02' } else { Write-Output 'OK' }\n"
            "}\n",
            encoding="utf-8",
        )

        if str(hpc_dir) not in sys.path:
            sys.path.insert(0, str(hpc_dir))
        gate = _load_mod("v10r4_gate", hpc_dir / "mode1_execution_gate.py")
        pf = _load_mod("v10r4_pf", hpc_dir / "preflight_package49_authorization.py")

        sv_batch = json.loads(tsv_man.read_text(encoding="utf-8"))
        sv_man_sha = hashlib.sha256(tsv_man.read_bytes()).hexdigest().lower()

        class _FakeProc:
            def __init__(self, rc=0, out=""):
                self.returncode, self.stdout, self.stderr = rc, out, ""

        real_sub_run, real_sub_call = subprocess.run, subprocess.call
        def _mock_sub_run(cmd, *a, **kw):
            if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == "qstat":
                if len(cmd) >= 2 and cmd[1] == "-Qf":
                    return _FakeProc(0, "Queue: entry_imfdfkmq\nqueue_type = Route\nroute_destinations = normal_imfdfkmq\nenabled = True\nstarted = True\n")
                return _FakeProc(0, "Job Id: 1429182.mmaster02\n    job_state = R\n")
            return real_sub_run(cmd, *a, **kw)
        def _mock_run_shell(body, expected_status=0):
            m = re.search(r"export CAPTURE=([^\n]+)", body)
            if m:
                cap = Path(m.group(1).strip())
                if "notify_submitted" in body:
                    cap.write_text(
                        "[PREFLIGHT_TEST - SUBMITTED]\n[PREFLIGHT_TEST - STARTED]\n"
                        "[PREFLIGHT_TEST - COMPLETED]\n[PREFLIGHT_TEST - COMPLETED]\n"
                        "[PREFLIGHT_TEST - FAILED]\n[PREFLIGHT_TEST - TERMINATED]\n",
                        encoding="utf-8",
                    )
                elif "exit 0" in body:
                    cap.write_text("[PREFLIGHT_TEST - COMPLETED]\n", encoding="utf-8")
                elif "exit 1" in body:
                    cap.write_text("[PREFLIGHT_TEST - FAILED]\n", encoding="utf-8")
                else:
                    cap.write_text("[PREFLIGHT_TEST - TERMINATED]\n", encoding="utf-8")
                return ""
            return " /opt/intel/ifort"

        orig = (pf._remote_fs_path, pf._stat_mode, pf.subprocess.run, pf.subprocess.call, pf.run_shell, pf.shutil.which, pf.Path.home)
        try:
            pf._remote_fs_path = lambda p: scratch_root / p.lstrip("/")
            pf._stat_mode = lambda p: 0o600
            pf.subprocess.run = _mock_sub_run
            pf.subprocess.call = lambda cmd, *a, **kw: 0 if (isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == "bash" and cmd[1] == "-n") else real_sub_call(cmd, *a, **kw)
            pf.run_shell = _mock_run_shell
            pf.shutil.which = lambda n: "/usr/sbin/sendmail" if n == "sendmail" else None
            pf.Path.home = classmethod(lambda cls: fake_home)

            payload = {
                "files": sv_batch["files"], "manifest_filename": tsv_man.name, "manifest_sha256": sv_man_sha,
                "command_sha256": sv_batch["jobs"][0]["command_sha256"], "submission_queue": "entry_imfdfkmq",
                "batch": copy.deepcopy(sv_batch),
            }
            sv_proof = pf.check(payload)
            assert sv_proof["passed"] is True
            assert sv_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V4"]["status"] == "PASS"
            assert sv_proof["datachecks"]["PK_C1_C00_EXP5R1_DONOR_V4"]["receipt_sha256"] == real_rcpt["receipt_sha256"]

            assert gate.prepare({"manifest_path": str(tsv_man), "preflight": sv_proof}, root=troot) == sv_man_sha
            r_sv = gate.reserve(sv_batch["jobs"][0]["command"], root=troot)
            assert str(r_sv).startswith("RES-M1C3-N2-")

            ps_sv = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tsv_man), "-Job", "PK_C1_C00_EXP5R1_DONOR_V4"],
                cwd=str(troot), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
            )
            assert ps_sv.returncode == 0, f"V4 Stage-2 failed: {ps_sv.stdout}\n{ps_sv.stderr}"
            assert "1499931.mmaster02" in ps_sv.stdout
            slog = ssh_log.read_text(encoding="utf-8").splitlines()
            # Exactly 4 SSH calls: notify helper, 1 UploadFile (cb_obstacle_v1.txt), 1 batched small cb_*, 1 qsub (+ 1 notify_submitted = 5)
            assert sum(1 for ln in slog if ln.startswith("UPLOAD ")) == 1
            assert len(slog) == 5, f"Expected 5 compact SSH calls, got {len(slog)}: {slog}"

            with pytest.raises(Exception):
                gate.reserve(sv_batch["jobs"][0]["command"], root=troot)
        finally:
            (pf._remote_fs_path, pf._stat_mode, pf.subprocess.run, pf.subprocess.call, pf.run_shell, pf.shutil.which, pf.Path.home) = orig


def test_v10r4_small_cb_only_g0_r1_backward_compat():
    """Verify V10R4 Submit-Mode1Batch.ps1 also batches 6 small <=8192B cb_* files (0 -UploadFile calls) and preserves G0 R1."""
    g0_dc = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc"
    with tempfile.TemporaryDirectory() as td:
        troot = Path(td)
        hpc_dir = troot / "scripts/hpc"
        shutil.copytree(LIVE_HPC, hpc_dir)
        for fn in ("Submit-Mode1Batch.ps1", "exp_v5_g0_patch_trust_root.py", "preflight_package49_authorization.py"):
            shutil.copy2(CAND_V4 / fn, hpc_dir / fn)
        tg0 = troot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc"
        shutil.copytree(g0_dc, tg0)
        man_p = tg0 / "M1_EXP5R1_PATCH_EQ_Q1_DC_MANIFEST.json"
        man_sha_upper = hashlib.sha256(man_p.read_bytes()).hexdigest().upper()
        (troot / "project_coordination").mkdir(parents=True, exist_ok=True)
        (troot / "project_coordination/MODE1_BATCH_SUBMISSIONS.json").write_text("{}", encoding="utf-8")
        (troot / "project_coordination/MODE1_EXECUTION_LEDGER.json").write_text(
            json.dumps({
                "g0_exp5_reservations": {"RES-M1G0-EXP5R1-PATCH-DC-0001": {"manifest_sha256": man_sha_upper}},
                "g0_exp5_stage1_dc": {},
            }),
            encoding="utf-8",
        )

        ag_dir = troot / ".agents/scripts"
        ag_dir.mkdir(parents=True, exist_ok=True)
        ssh_log = troot / "g0_ssh.log"
        decoded_dir = troot / "decoded_cb"
        decoded_dir.mkdir(parents=True, exist_ok=True)
        (troot / ".agents/qsub-safety-gate.ps1").write_text("Write-Output '{\"decision\":\"allow\",\"reason\":\"mock\"}'\n", encoding="utf-8")
        (ag_dir / "Invoke-GuardedSsh.ps1").write_text(
            "param([string]$RemoteCommand='',[string]$UploadFile='',[string]$RemotePath='')\n"
            "if($UploadFile){\n"
            f"  Add-Content -LiteralPath '{ssh_log}' -Value ('UPLOAD ' + $RemotePath)\n"
            "  Write-Output 'GUARDED_UPLOAD_COMPLETE'\n"
            "} else {\n"
            f"  Add-Content -LiteralPath '{ssh_log}' -Value ('CMD ' + $RemoteCommand)\n"
            "  if($RemoteCommand -match '^qsub '){ Write-Output '1499932.mmaster02' } else { Write-Output 'OK' }\n"
            "}\n",
            encoding="utf-8",
        )
        r = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
             str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(man_p), "-Job", "PK_EXP5R1_PATCH_EQ_Q1_DC"],
            cwd=str(troot), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r.returncode == 0, f"G0 small-cb backward compat failed: {r.stdout}\n{r.stderr}"
        assert "1499932.mmaster02" in r.stdout
        slog = ssh_log.read_text(encoding="utf-8").splitlines()
        assert sum(1 for ln in slog if ln.startswith("UPLOAD ")) == 0
        assert len(slog) == 5, f"Expected 5 compact SSH calls (helper, batched-cb, dc-binding, qsub, notify_submitted), got {len(slog)}: {slog}"
        import base64
        batch_lines = []
        for ln in slog:
            m = re.search(r"sys\.argv\.pop\(1\)\)\)\'\s+([A-Za-z0-9+/=]+)\s+\S+\s+([A-Za-z0-9+/=]+)", ln)
            if m:
                inner_py = base64.b64decode(m.group(1)).decode("utf-8")
                if "json.loads" in inner_py:
                    batch_lines.append((inner_py, base64.b64decode(m.group(2)).decode("utf-8")))
        assert len(batch_lines) == 1
        cb_map = json.loads(batch_lines[0][1])
        assert len(cb_map) == 6
        for fn, b64s in cb_map.items():
            assert base64.b64decode(b64s) == (tg0 / fn).read_bytes()
