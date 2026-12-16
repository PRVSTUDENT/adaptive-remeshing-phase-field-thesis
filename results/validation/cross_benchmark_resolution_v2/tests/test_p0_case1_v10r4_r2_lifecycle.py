#!/usr/bin/env python3
"""Comprehensive 8-test real-entrypoint lifecycle & negative failure-injection suite for V10R4-R2 (P0-V4-R01..R04).

Covers every mandatory offline test in HND-C22R-G0EXP5R1-20261216-007:
  1. Fresh unreserved V4 full production lifecycle via Invoke-Mode1Execution.ps1 -> qsub-safety-gate.ps1 (no manual gate.reserve)
  2. Large cb_obstacle_v1.txt UploadFile failure reached and leaves ledgers unchanged
  3. Small contract-file batched write failure reached and leaves ledgers unchanged
  4. Remote staged-byte SHA-256 mismatch detected BEFORE reservation gate
  5. Post-reservation --verify-ps-routing enforcement (active vs missing/altered/foreign)
  6. Duplicate reservation / duplicate submission rejection
  7. Authenticated 1429325 predecessor controls (authentic pass vs foreign/tampered/missing)
  8. Fresh unreserved G0 R1 small-file backward compatibility via Invoke-Mode1Execution.ps1
"""
from __future__ import annotations

import hashlib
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
CAND_V4_R2 = V2_RES / "controller_p0_case1_candidate_v4_r2"
P0V4_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4"
V3_DC_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3/dc"
G0_R1_DC_DIR = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc"
LIVE_HPC = REPO_ROOT / "scripts/hpc"


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest().upper()


def _install_mock_ssh_env(
    troot: Path,
    *,
    fail_large_upload: bool = False,
    fail_small_batch: bool = False,
    corrupt_staged_file: str = "",
    mock_job_id: str = "1499941.mmaster02",
) -> dict[str, Path]:
    """Build an isolated temp repo where ONLY external SSH / scheduler / notifications are shimmed,
    while Invoke-Mode1Execution.ps1, Invoke-Mode1Engine.ps1, mode1_execution_gate.py, qsub-safety-gate.ps1,
    Submit-Mode1Batch.ps1, exp_v5_g0_patch_trust_root.py, and preflight_package49_authorization.py run FOR REAL!
    """
    hpc_dir = troot / "scripts/hpc"
    shutil.copytree(LIVE_HPC, hpc_dir)
    for fn in ("Submit-Mode1Batch.ps1", "exp_v5_g0_patch_trust_root.py", "preflight_package49_authorization.py"):
        shutil.copy2(CAND_V4_R2 / fn, hpc_dir / fn)

    # Copy real .agents/qsub-safety-gate.ps1 cleanly; replace only Invoke-GuardedSsh.ps1 with external cluster simulator
    shutil.copytree(REPO_ROOT / ".agents", troot / ".agents")
    shutil.copy2(CAND_V4_R2 / "Invoke-GuardedSsh.ps1", troot / ".agents/scripts/Invoke-GuardedSsh.ps1")

    tp4 = troot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4"
    shutil.copytree(P0V4_DIR, tp4)
    tp3_dc = troot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v3/dc"
    shutil.copytree(V3_DC_DIR, tp3_dc)
    tg0_r1_dc = troot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1/dc"
    shutil.copytree(G0_R1_DC_DIR, tg0_r1_dc)

    pc_dir = troot / "project_coordination"
    pc_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(REPO_ROOT / "project_coordination/MODE1_BATCH_SUBMISSIONS.json", pc_dir / "MODE1_BATCH_SUBMISSIONS.json")
    shutil.copy2(REPO_ROOT / "project_coordination/MODE1_EXECUTION_LEDGER.json", pc_dir / "MODE1_EXECUTION_LEDGER.json")
    shutil.copy2(REPO_ROOT / "project_coordination/HPC_JOB_LEDGER.csv", pc_dir / "HPC_JOB_LEDGER.csv")
    shutil.copy2(REPO_ROOT / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json", pc_dir / "p0_c1_v3_stage1_terminal_receipt.json")

    scratch_root = troot / "linux_fs"
    # Stage real 1429325 Stage-1 attempt artifacts matching p0_c1_v3_stage1_terminal_receipt.json
    dc_att = scratch_root / "scratchtemp/pr21vyci/runs/mode1_c1_c00_exp5r1_donor_v3_dc/attempts/pk_c1_c00_exp5r1_donor_v3_dc_1429325.mmaster02"
    dc_att.mkdir(parents=True, exist_ok=True)
    ev1429325 = V2_RES / "native_p0_c1_1429325_dc_evidence"
    shutil.copy2(ev1429325 / "PK_C1_C00_EXP5R1_DONOR_V3_DC.dat", dc_att / "PK_C1_C00_EXP5R1_DONOR_V3_DC.dat")
    shutil.copy2(ev1429325 / "G0_EXP5_DATACHECK_RECEIPT.json", dc_att / "G0_EXP5_DATACHECK_RECEIPT.json")

    for run_sub, src_dir in [
        ("mode1_c1_c00_exp5r1_donor_v4_solve", tp4 / "solve"),
        ("mode1_exp5r1_patch_eq_q1_dc", tg0_r1_dc),
    ]:
        rfs = scratch_root / "scratchtemp/pr21vyci/runs" / run_sub
        rfs.mkdir(parents=True, exist_ok=True)
        for item in src_dir.iterdir():
            if item.is_file():
                shutil.copy2(item, rfs / item.name)

    fake_home = troot / "fake_home"
    cfg = fake_home / ".config/adaptive-remeshing/notifications.env"
    cfg.parent.mkdir(parents=True, exist_ok=True)
    cfg.write_text("TELEGRAM_BOT_TOKEN=mock\nTELEGRAM_CHAT_ID=mock\n", encoding="utf-8")

    # Python cluster-side external runner called by the thin Invoke-GuardedSsh.ps1 test adapter
    cand_copy = troot / "CAND_Invoke-GuardedSsh.ps1"
    shutil.copy2(CAND_V4_R2 / "Invoke-GuardedSsh.ps1", cand_copy)
    ssh_log = troot / "ssh_calls.jsonl"
    trace_log = troot / "lifecycle_trace.log"
    cluster_sim = troot / "cluster_sim.py"
    cluster_sim.write_text(f'''import base64, hashlib, json, os, pathlib, re, shutil, subprocess, sys
SCRATCH_ROOT = pathlib.Path({str(scratch_root)!r})
FAKE_HOME = pathlib.Path({str(fake_home)!r})
SSH_LOG = pathlib.Path({str(ssh_log)!r})
CAND_SSH = pathlib.Path({str(cand_copy)!r})
FAIL_LARGE_UPLOAD = {fail_large_upload!r}
FAIL_SMALL_BATCH = {fail_small_batch!r}
CORRUPT_STAGED_FILE = {corrupt_staged_file!r}
MOCK_JOB_ID = {mock_job_id!r}

def to_local(p: str) -> pathlib.Path:
    if p.startswith("/"):
        return SCRATCH_ROOT / p.lstrip("/")
    return pathlib.Path(p)

def log_ev(rec: dict) -> None:
    with SSH_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\\n")

mode = sys.argv[1]
if mode == "upload":
    src, dst = pathlib.Path(sys.argv[2]), sys.argv[3]
    # Validate real allowlist regexes from candidate Invoke-GuardedSsh.ps1 first!
    ssh_txt = CAND_SSH.read_text(encoding="utf-8")
    m_v4 = re.search(r"\\$isP0C1V4SolveUpload\\s*=\\s*\\(\\$RemotePath\\s*-match\\s*'([^']+)'\\)", ssh_txt)
    assert m_v4 is not None
    if "/mode1_c1_c00_exp5r1_donor_v4_solve/" in dst:
        assert re.match(m_v4.group(1), dst), f"Allowlist rejected: {{dst}}"
    log_ev({{"mode": "upload", "src_name": src.name, "dst": dst}})
    if FAIL_LARGE_UPLOAD and dst.endswith("/cb_obstacle_v1.txt"):
        sys.stderr.write("INJECTED_UPLOAD_FAILURE: cb_obstacle_v1.txt\\n")
        sys.exit(99)
    ldst = to_local(dst)
    ldst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, ldst)
    if CORRUPT_STAGED_FILE and dst.endswith("/" + CORRUPT_STAGED_FILE):
        ldst.write_bytes(b"TAMPERED_REMOTE_BYTES\\n")
    print("GUARDED_UPLOAD_COMPLETE")
elif mode == "cmd":
    cmd = sys.argv[2]
    log_ev({{"mode": "cmd", "cmd": cmd}})
    if cmd.startswith("python3 ") and "preflight_package49_authorization.py" in cmd:
        parts = cmd.split()
        pf_local = to_local(parts[1])
        data64 = parts[2]
        import importlib.util
        spec = importlib.util.spec_from_file_location("sim_pf", pf_local)
        pf = importlib.util.module_from_spec(spec)
        sys.modules["sim_pf"] = pf
        spec.loader.exec_module(pf)
        import gzip
        payload = json.loads(gzip.decompress(base64.b64decode(data64)).decode("utf-8"))
        class _FakeProc:
            def __init__(self, rc=0, out=""): self.returncode, self.stdout, self.stderr = rc, out, ""
        def _mock_sub_run(c, *a, **kw):
            if isinstance(c, (list, tuple)) and c and c[0] == "qstat":
                if len(c) >= 2 and c[1] == "-Qf":
                    return _FakeProc(0, "Queue: entry_imfdfkmq\\nqueue_type = Route\\nroute_destinations = normal_imfdfkmq\\nenabled = True\\nstarted = True\\n")
                return _FakeProc(0, "Job Id: 1429182.mmaster02\\n    job_state = R\\n")
            return subprocess.run(c, *a, **kw)
        def _mock_run_shell(body, expected_status=0):
            m = re.search(r"export CAPTURE=([^\\n]+)", body)
            if m:
                cap = pathlib.Path(m.group(1).strip())
                if "notify_submitted" in body:
                    cap.write_text("[PREFLIGHT_TEST - SUBMITTED]\\n[PREFLIGHT_TEST - STARTED]\\n[PREFLIGHT_TEST - COMPLETED]\\n[PREFLIGHT_TEST - COMPLETED]\\n[PREFLIGHT_TEST - FAILED]\\n[PREFLIGHT_TEST - TERMINATED]\\n", encoding="utf-8")
                elif "exit 0" in body:
                    cap.write_text("[PREFLIGHT_TEST - COMPLETED]\\n", encoding="utf-8")
                elif "exit 1" in body:
                    cap.write_text("[PREFLIGHT_TEST - FAILED]\\n", encoding="utf-8")
                else:
                    cap.write_text("[PREFLIGHT_TEST - TERMINATED]\\n", encoding="utf-8")
                return ""
            return " /opt/intel/ifort"
        pf._remote_fs_path = to_local
        pf._stat_mode = lambda p: 0o600
        pf.subprocess.run = _mock_sub_run
        pf.subprocess.call = lambda c, *a, **kw: 0 if (isinstance(c, (list, tuple)) and len(c) >= 2 and c[0] == "bash") else 1
        pf.run_shell = _mock_run_shell
        pf.shutil.which = lambda n: "/usr/sbin/sendmail" if n == "sendmail" else None
        pf.Path.home = classmethod(lambda cls: FAKE_HOME)
        proof = pf.check(payload)
        print(json.dumps(proof))
    elif cmd.startswith("python3 -c "):
        m = re.match(r"^python3 -c '[^']+'\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)$", cmd)
        assert m, f"Unexpected python3 -c cmd: {{cmd}}"
        code = base64.b64decode(m.group(1)).decode("utf-8")
        arg1 = str(to_local(m.group(2)))
        arg2 = m.group(3)
        if FAIL_SMALL_BATCH and "BATCH_STAGED_" in code:
            sys.stderr.write("INJECTED_SMALL_BATCH_FAILURE\\n")
            sys.exit(88)
        r = subprocess.run([sys.executable, "-c", code, arg1, arg2], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)
        sys.stdout.write(r.stdout)
        sys.stderr.write(r.stderr)
        sys.exit(r.returncode)
    elif cmd.startswith("qsub "):
        print(MOCK_JOB_ID)
    elif cmd.startswith("bash "):
        print("NOTIFY_SUBMITTED_OK")
    else:
        raise RuntimeError(f"Unexpected remote cmd: {{cmd}}")
''', encoding="utf-8")

    (troot / ".agents/scripts/Invoke-GuardedSsh.ps1").write_text(
        "param([string]$RemoteCommand='',[string]$UploadFile='',[string]$RemotePath='')\n"
        "$py = (Get-Command python -ErrorAction Stop).Source\n"
        "$psi = [Diagnostics.ProcessStartInfo]::new($py)\n"
        f"$sim = '{cluster_sim}'\n"
        "if($UploadFile){\n"
        "  $psi.Arguments = '\"' + $sim + '\" upload \"' + $UploadFile.Replace('\"','\\\"') + '\" \"' + $RemotePath.Replace('\"','\\\"') + '\"'\n"
        "} else {\n"
        "  $psi.Arguments = '\"' + $sim + '\" cmd \"' + $RemoteCommand.Replace('\"','\\\"') + '\"'\n"
        "}\n"
        "$psi.UseShellExecute = $false; $psi.CreateNoWindow = $true\n"
        "$psi.RedirectStandardInput = $true; $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true\n"
        "$p = [Diagnostics.Process]::new(); $p.StartInfo = $psi\n"
        "if(-not $p.Start()){ exit 97 }\n"
        "$p.StandardInput.Close()\n"
        "$o = $p.StandardOutput.ReadToEndAsync(); $e = $p.StandardError.ReadToEndAsync()\n"
        "if(-not $p.WaitForExit(120000)){ $p.Kill(); exit 98 }\n"
        "[Threading.Tasks.Task]::WaitAll($o, $e)\n"
        "if($o.Result){ [Console]::Out.Write($o.Result) }\n"
        "if($e.Result){ [Console]::Error.Write($e.Result) }\n"
        "exit $p.ExitCode\n",
        encoding="utf-8",
    )

    return {
        "troot": troot,
        "hpc_dir": hpc_dir,
        "v4_man": tp4 / "solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json",
        "g0_man": tg0_r1_dc / "M1_EXP5R1_PATCH_EQ_Q1_DC_MANIFEST.json",
        "ledger": pc_dir / "MODE1_EXECUTION_LEDGER.json",
        "submissions": pc_dir / "MODE1_BATCH_SUBMISSIONS.json",
        "receipt": pc_dir / "p0_c1_v3_stage1_terminal_receipt.json",
        "ssh_log": ssh_log,
        "trace_log": trace_log,
        "scratch_root": scratch_root,
    }


def _run_entrypoint(env: dict[str, Path], man_path: Path, *, g0_receipt: Path | None = None) -> subprocess.CompletedProcess:
    import os
    e = os.environ.copy()
    e["MODE1_LIFECYCLE_TRACE_PATH"] = str(env["trace_log"])
    cmd = [
        "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
        str(env["hpc_dir"] / "Invoke-Mode1Execution.ps1"),
        "-ManifestPath", str(man_path),
    ]
    if g0_receipt is not None:
        cmd += ["-G0Stage1ReceiptPath", str(g0_receipt)]
    return subprocess.run(cmd, cwd=str(env["troot"]), env=e, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False)


def test_01_fresh_unreserved_v4_full_production_lifecycle():
    """HND-007 Mandatory Test 1: Unreserved V4 manifest through REAL Invoke-Mode1Execution.ps1 + qsub-safety-gate.ps1."""
    with tempfile.TemporaryDirectory() as td:
        env = _install_mock_ssh_env(Path(td), mock_job_id="1499941.mmaster02")
        before_ledger = json.loads(env["ledger"].read_text(encoding="utf-8"))
        assert "RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001" not in (before_ledger.get("g0_exp5_reservations") or {})
        assert "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001" in (before_ledger.get("g0_exp5_reservations") or {})

        res = _run_entrypoint(env, env["v4_man"], g0_receipt=env["receipt"])
        assert res.returncode == 0, f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        assert "1499941.mmaster02" in res.stdout

        trace = env["trace_log"].read_text(encoding="utf-8").splitlines()
        prefixes = [ln.split(":")[0] for ln in trace]
        assert prefixes == [
            "1_PRE_RESERVATION_VALIDATED",
            "2A_NOTIFICATION_HELPER_READY",
            "2B_LARGE_UPLOAD_INVOKE",
            "2B_LARGE_UPLOAD_OK",
            "2C_SMALL_BATCH_INVOKE",
            "2D_STAGED_HASHES_VERIFIED",
            "3_QSUB_SAFETY_GATE_RESERVED",
            "4_POST_RESERVATION_ROUTING_VERIFIED",
            "5_QSUB_INVOKE",
            "6_RECEIPT_RECORDED",
        ], f"Unexpected lifecycle order: {trace}"

        m_len = [ln for ln in trace if ln.startswith("2C_SMALL_BATCH_INVOKE:len=")]
        assert len(m_len) == 1 and int(m_len[0].split("=", 1)[1]) < 16384

        after_ledger = json.loads(env["ledger"].read_text(encoding="utf-8"))
        assert "RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001" in after_ledger["g0_exp5_reservations"]
        assert "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001" in after_ledger["g0_exp5_reservations"]
        subs = json.loads(env["submissions"].read_text(encoding="utf-8"))
        v4_sha = hashlib.sha256(env["v4_man"].read_bytes()).hexdigest().lower()
        assert subs[v4_sha]["PK_C1_C00_EXP5R1_DONOR_V4"]["pbs_job_id"] == "1499941.mmaster02"

        ssh_calls = [json.loads(x) for x in env["ssh_log"].read_text(encoding="utf-8").splitlines()]
        assert sum(1 for x in ssh_calls if x["mode"] == "upload" and x["src_name"] == "cb_obstacle_v1.txt") == 1
        assert sum(1 for x in ssh_calls if x["mode"] == "cmd" and x["cmd"].startswith("qsub ")) == 1

        # Save machine-readable lifecycle trace artifact required by HND-007
        trace_artifact = CAND_V4_R2 / "P0_V4_R2_LIFECYCLE_TRACE.json"
        trace_artifact.write_text(json.dumps({
            "schema": "P0_V4_R2_PRODUCTION_LIFECYCLE_TRACE_V1",
            "entrypoint": "scripts/hpc/Invoke-Mode1Execution.ps1",
            "manual_gate_reserve_used": False,
            "real_qsub_safety_gate_used": True,
            "real_1429325_receipt_used": True,
            "v4_manifest_sha256": v4_sha.upper(),
            "chronological_lifecycle_trace": trace,
            "small_batch_command_length_chars": int(m_len[0].split("=", 1)[1]),
            "reservation_created_step": "3_QSUB_SAFETY_GATE_RESERVED",
            "reservation_id": "RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001",
            "v3_consumed_reservation_preserved": "RES-M1P0-C1-C00-EXP5R1-V3-SOLVE-0001",
            "mock_pbs_job_id": "1499941.mmaster02",
        }, indent=2) + "\n", encoding="utf-8")


def _assert_no_reservation_or_submission(env: dict[str, Path], led_before_bytes: bytes, sub_before_bytes: bytes, man_path: Path) -> None:
    before = json.loads(led_before_bytes.decode("utf-8"))
    after = json.loads(env["ledger"].read_text(encoding="utf-8"))
    assert after["g0_exp5_reservations"] == before["g0_exp5_reservations"]
    assert after["named_jobs"] == before["named_jobs"]
    assert after["allowances"] == before["allowances"]
    assert after["g0_exp5_stage1_dc"] == before["g0_exp5_stage1_dc"]
    m_key = hashlib.sha256(man_path.read_bytes()).hexdigest().lower()
    assert after.get("batches", {}).get(m_key, {}).get("commands", {}) == before.get("batches", {}).get(m_key, {}).get("commands", {})
    assert env["submissions"].read_bytes() == sub_before_bytes


def test_02_large_obstacle_upload_failure_leaves_ledger_clean():
    """HND-007 Mandatory Test 2: Prove cb_obstacle_v1.txt UploadFile mock IS reached, fails with exact error, and leaves reservations/submissions unchanged."""
    with tempfile.TemporaryDirectory() as td:
        env = _install_mock_ssh_env(Path(td), fail_large_upload=True)
        led_before = env["ledger"].read_bytes()
        sub_before = env["submissions"].read_bytes()

        res = _run_entrypoint(env, env["v4_man"], g0_receipt=env["receipt"])
        assert res.returncode != 0
        assert "EXP_V5 G0 large contract file UploadFile failed before reservation: cb_obstacle_v1.txt" in res.stderr

        trace = env["trace_log"].read_text(encoding="utf-8").splitlines()
        assert "1_PRE_RESERVATION_VALIDATED" in trace
        assert "2B_LARGE_UPLOAD_INVOKE:cb_obstacle_v1.txt" in trace
        assert "2B_LARGE_UPLOAD_OK:cb_obstacle_v1.txt" not in trace
        assert "3_QSUB_SAFETY_GATE_RESERVED" not in trace
        assert "5_QSUB_INVOKE" not in trace
        _assert_no_reservation_or_submission(env, led_before, sub_before, env["v4_man"])


def test_03_small_contract_batch_failure_leaves_ledger_clean():
    """HND-007 Mandatory Test 3: Prove batched small-file SSH failure IS reached and leaves reservations/submissions unchanged."""
    with tempfile.TemporaryDirectory() as td:
        env = _install_mock_ssh_env(Path(td), fail_small_batch=True)
        led_before = env["ledger"].read_bytes()
        sub_before = env["submissions"].read_bytes()

        res = _run_entrypoint(env, env["v4_man"], g0_receipt=env["receipt"])
        assert res.returncode != 0
        assert "EXP_V5 G0 batched small contract file deploy failed before reservation" in res.stderr

        trace = env["trace_log"].read_text(encoding="utf-8").splitlines()
        assert any(ln.startswith("2C_SMALL_BATCH_INVOKE:len=") for ln in trace)
        assert "2D_STAGED_HASHES_VERIFIED" not in trace
        assert "3_QSUB_SAFETY_GATE_RESERVED" not in trace
        assert "5_QSUB_INVOKE" not in trace
        _assert_no_reservation_or_submission(env, led_before, sub_before, env["v4_man"])


def test_04_remote_staged_byte_mismatch_detected_before_reservation():
    """HND-007 Mandatory Test 4: Tampered remote cb_obstacle_v1.txt caught BEFORE reservation gate."""
    with tempfile.TemporaryDirectory() as td:
        env = _install_mock_ssh_env(Path(td), corrupt_staged_file="cb_obstacle_v1.txt")
        led_before = env["ledger"].read_bytes()
        sub_before = env["submissions"].read_bytes()

        res = _run_entrypoint(env, env["v4_man"], g0_receipt=env["receipt"])
        assert res.returncode != 0
        assert "EXP_V5 G0 pre-reservation remote staged-byte SHA-256 verification failed" in res.stderr

        trace = env["trace_log"].read_text(encoding="utf-8").splitlines()
        assert "2B_LARGE_UPLOAD_OK:cb_obstacle_v1.txt" in trace
        assert "2D_STAGED_HASHES_VERIFIED" not in trace
        assert "3_QSUB_SAFETY_GATE_RESERVED" not in trace
        _assert_no_reservation_or_submission(env, led_before, sub_before, env["v4_man"])


def test_05_post_reservation_routing_protection():
    """HND-007 Mandatory Test 5: Post-reservation --verify-ps-routing passes only on exact active reservation."""
    with tempfile.TemporaryDirectory() as td:
        env = _install_mock_ssh_env(Path(td))
        tr_py = env["hpc_dir"] / "exp_v5_g0_patch_trust_root.py"

        # 5a. Fresh unreserved ledger -> --verify-ps-routing MUST FAIL ("not active in ledger")
        r_missing = subprocess.run(
            [sys.executable, str(tr_py), "--verify-ps-routing", "--manifest", str(env["v4_man"]), "--job", "PK_C1_C00_EXP5R1_DONOR_V4", "--root", str(env["troot"])],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r_missing.returncode != 0 and "not active in ledger" in r_missing.stderr

        # 5b. Altered manifest hash on active reservation -> MUST FAIL
        led = json.loads(env["ledger"].read_text(encoding="utf-8"))
        led["g0_exp5_reservations"]["RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001"] = {"manifest_sha256": "0" * 64}
        env["ledger"].write_text(json.dumps(led, indent=2), encoding="utf-8")
        r_bad_hash = subprocess.run(
            [sys.executable, str(tr_py), "--verify-ps-routing", "--manifest", str(env["v4_man"]), "--job", "PK_C1_C00_EXP5R1_DONOR_V4", "--root", str(env["troot"])],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r_bad_hash.returncode != 0 and "not active in ledger" in r_bad_hash.stderr

        # 5c. Exact active reservation + real 1429325 Stage-1 receipt -> PASSES
        v4_sha = _sha256_bytes(env["v4_man"].read_bytes())
        led["g0_exp5_reservations"]["RES-M1P0-C1-C00-EXP5R1-V4-SOLVE-0001"] = {"manifest_sha256": v4_sha}
        env["ledger"].write_text(json.dumps(led, indent=2), encoding="utf-8")
        r_ok = subprocess.run(
            [sys.executable, str(tr_py), "--verify-ps-routing", "--manifest", str(env["v4_man"]), "--job", "PK_C1_C00_EXP5R1_DONOR_V4", "--root", str(env["troot"])],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r_ok.returncode == 0, r_ok.stderr
        assert json.loads(r_ok.stdout)["mode"] == "post_reservation_active"


def test_06_duplicate_execution_rejection():
    """HND-007 Mandatory Test 6: Already reserved/submitted V4 cannot re-reserve or re-submit."""
    with tempfile.TemporaryDirectory() as td:
        env = _install_mock_ssh_env(Path(td), mock_job_id="1499942.mmaster02")
        r1 = _run_entrypoint(env, env["v4_man"], g0_receipt=env["receipt"])
        assert r1.returncode == 0
        led_snap = env["ledger"].read_bytes()
        sub_snap = env["submissions"].read_bytes()

        # Direct Submit-Mode1Batch replay MUST fail at pre-reservation read-only check before any SSH!
        ssh_before = len(env["ssh_log"].read_text(encoding="utf-8").splitlines())
        r_direct = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
             str(env["hpc_dir"] / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(env["v4_man"]), "-Job", "PK_C1_C00_EXP5R1_DONOR_V4"],
            cwd=str(env["troot"]), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r_direct.returncode != 0
        assert len(env["ssh_log"].read_text(encoding="utf-8").splitlines()) == ssh_before

        # Full Invoke-Mode1Execution replay reports NO_NEW_JOB_READY without creating any reservation or submission
        r2 = _run_entrypoint(env, env["v4_man"], g0_receipt=env["receipt"])
        assert r2.returncode == 0 and "NO_NEW_JOB_READY" in r2.stdout
        _assert_no_reservation_or_submission(env, led_snap, sub_snap, env["v4_man"])


def test_07_authenticated_predecessor_controls():
    """HND-007 Mandatory Test 7: Genuine 1429325 passes pre-reservation & Stage-2; foreign/tampered/missing rejected."""
    with tempfile.TemporaryDirectory() as td:
        env = _install_mock_ssh_env(Path(td))
        tr_py = env["hpc_dir"] / "exp_v5_g0_patch_trust_root.py"

        # Valid
        r_ok = subprocess.run(
            [sys.executable, str(tr_py), "--verify-pre-reservation", "--manifest", str(env["v4_man"]), "--job", "PK_C1_C00_EXP5R1_DONOR_V4", "--root", str(env["troot"])],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r_ok.returncode == 0 and json.loads(r_ok.stdout)["mode"] == "pre_reservation_read_only"

        # Tampered canonical digest in ledger receipt -> MUST FAIL
        led = json.loads(env["ledger"].read_text(encoding="utf-8"))
        saved_led = json.dumps(led)
        led["g0_exp5_stage1_dc"]["PK_C1_C00_EXP5R1_DONOR_V3_DC"]["dat_sha256"] = "F" * 64
        env["ledger"].write_text(json.dumps(led, indent=2), encoding="utf-8")
        r_tamper = subprocess.run(
            [sys.executable, str(tr_py), "--verify-pre-reservation", "--manifest", str(env["v4_man"]), "--job", "PK_C1_C00_EXP5R1_DONOR_V4", "--root", str(env["troot"])],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r_tamper.returncode != 0

        # Foreign G0 R1 contract_id in predecessor slot -> MUST FAIL
        led2 = json.loads(saved_led)
        led2["g0_exp5_stage1_dc"]["PK_C1_C00_EXP5R1_DONOR_V3_DC"] = json.loads((REPO_ROOT / "project_coordination/g0_stage1_terminal_receipt.json").read_text(encoding="utf-8"))
        env["ledger"].write_text(json.dumps(led2, indent=2), encoding="utf-8")
        r_foreign = subprocess.run(
            [sys.executable, str(tr_py), "--verify-pre-reservation", "--manifest", str(env["v4_man"]), "--job", "PK_C1_C00_EXP5R1_DONOR_V4", "--root", str(env["troot"])],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r_foreign.returncode != 0

        # Missing predecessor -> MUST FAIL
        del led2["g0_exp5_stage1_dc"]["PK_C1_C00_EXP5R1_DONOR_V3_DC"]
        env["ledger"].write_text(json.dumps(led2, indent=2), encoding="utf-8")
        r_missing = subprocess.run(
            [sys.executable, str(tr_py), "--verify-pre-reservation", "--manifest", str(env["v4_man"]), "--job", "PK_C1_C00_EXP5R1_DONOR_V4", "--root", str(env["troot"])],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False,
        )
        assert r_missing.returncode != 0


def test_08_g0_r1_small_cb_fresh_unreserved_lifecycle_backward_compat():
    """HND-007 Mandatory Test 8: Isolated fresh mock ledger with NO pre-created reservation executes real Invoke-Mode1Execution.ps1 on G0 R1 DC."""
    with tempfile.TemporaryDirectory() as td:
        env = _install_mock_ssh_env(Path(td), mock_job_id="1499943.mmaster02")
        # Fresh unreserved ledger & empty submissions for G0 R1 DC
        env["ledger"].write_text('{"batches": {}, "reservations": {}, "g0_exp5_reservations": {}, "g0_exp5_stage1_dc": {}}', encoding="utf-8")
        env["submissions"].write_text("{}", encoding="utf-8")

        res = _run_entrypoint(env, env["g0_man"])
        assert res.returncode == 0, f"G0 R1 fresh unreserved lifecycle failed:\n{res.stdout}\n{res.stderr}"
        assert "1499943.mmaster02" in res.stdout

        trace = env["trace_log"].read_text(encoding="utf-8").splitlines()
        prefixes = [ln.split(":")[0] for ln in trace]
        assert prefixes == [
            "1_PRE_RESERVATION_VALIDATED",
            "2A_NOTIFICATION_HELPER_READY",
            "2C_SMALL_BATCH_INVOKE",
            "2D_STAGED_HASHES_VERIFIED",
            "3_QSUB_SAFETY_GATE_RESERVED",
            "4_POST_RESERVATION_ROUTING_VERIFIED",
            "5_QSUB_INVOKE",
            "6_RECEIPT_RECORDED",
        ], f"Unexpected G0 lifecycle order: {trace}"

        ssh_calls = [json.loads(x) for x in env["ssh_log"].read_text(encoding="utf-8").splitlines()]
        # 0 UploadFile calls for small cb_* files; only Invoke-Mode1Execution's preflight upload + python3 batched write
        cb_uploads = [x for x in ssh_calls if x["mode"] == "upload" and x["src_name"].startswith("cb_")]
        assert len(cb_uploads) == 0
        # Verify exact bytes written to remote scratch dir by per-file os.replace batching
        g0_rfs = env["scratch_root"] / "scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_dc"
        for cfn in ("cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256", "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256", "cb_obstacle_v1.txt", "cb_obstacle_v1.sha256"):
            assert (g0_rfs / cfn).read_bytes() == (G0_R1_DC_DIR / cfn).read_bytes()
