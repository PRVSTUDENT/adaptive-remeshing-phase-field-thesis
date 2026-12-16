# -*- coding: utf-8 -*-
"""
Targeted regression tests closing CBV2-BLOCK-08..09 and G0-R05..R07 + G0-R10:
  - Isolated EXP_V5 G0 adapter (mode1-exp-v5-g0-patch-v1) genuine end-to-end DC ->
    Submit-Mode1Batch.ps1 -> record_g0_stage1_outcome -> SOLVE flow bound to production
    controller MODE1_BATCH_SUBMISSIONS.json, scheduler terminal observation (qstat -xf),
    watchdog exec_record, DAT provenance, and notification payload.
  - All 9 G0-R10 negative rejections (unrelated PBS ID, missing/unclosed scheduler record,
    foreign/manufactured DAT, empty/unrelated notification, overwrite/replay, recomputed receipt
    after execution identity tampering).
  - Preserves B45K V6 and RC03 V4 R3 manifest validation + PS1 AST zero errors.
"""
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[4]
V2_RES = REPO_ROOT / "results" / "validation" / "cross_benchmark_resolution_v2"
CAND_DIR = V2_RES / "controller_g0_exp5_candidate"
G0_DIR = REPO_ROOT / "models" / "pandey_kumar_mode1" / "335_crossbench_exp_v5_packages" / "G0_exp5_hanging_patch_q1"


def _load_candidate_gate():
    spec = importlib.util.spec_from_file_location("cand_gate", str(CAND_DIR / "mode1_execution_gate.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_candidate_preflight():
    spec = importlib.util.spec_from_file_location("cand_preflight", str(CAND_DIR / "preflight_package49_authorization.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_mock_proof(gate_mod, mpath: Path, batch: dict, status: str, dat_sha: str | None = None, rcpt_sha: str | None = None):
    files = {name: hashlib.sha256((mpath.parent / name).read_bytes()).hexdigest() for name in batch["files"]}
    key = hashlib.sha256(mpath.read_bytes()).hexdigest()
    job = batch["jobs"][0]
    dc_entry = {"status": status, "job_kind": job["job_kind"], "input_sha256": files[job["input"]], "dat_sha256": dat_sha}
    if rcpt_sha is not None:
        dc_entry["receipt_sha256"] = rcpt_sha
    return {
        "passed": True,
        "pbs_email_verified": True,
        "telegram_verified": True,
        "candidate_manifest_sha256": key,
        "file_hashes": files,
        "batch_spec_sha256": gate_mod.digest(json.dumps(batch, sort_keys=True, separators=(",", ":")).encode()),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "active_job_count": 0,
        "datachecks": {job["id"]: dc_entry},
    }


def _build_shadow_repo(troot: Path):
    (troot / "project_coordination").mkdir(parents=True, exist_ok=True)
    hpc_dir = troot / "scripts" / "hpc"
    shutil.copytree(REPO_ROOT / "scripts" / "hpc", hpc_dir)
    for fn in ("exp_v5_g0_patch_trust_root.py", "mode1_execution_gate.py", "preflight_package49_authorization.py", "Submit-Mode1Batch.ps1"):
        shutil.copy2(CAND_DIR / fn, hpc_dir / fn)
    tg0 = troot / "models" / "pandey_kumar_mode1" / "335_crossbench_exp_v5_packages" / "G0_exp5_hanging_patch_q1"
    shutil.copytree(G0_DIR, tg0)
    return hpc_dir, tg0


def run_genuine_g0_producer_offline(
    scratch_root: Path,
    dc_dir: Path,
    manifest_sha256: str,
    pbs_id: str = "1499901.mmaster02",
    override_run_rel: str | None = None,
) -> dict:
    """G0-R10A: Run the ACTUAL pinned dc/n2_execution_guard.py (run-watchdog + verify-datacheck)
    using a harmless local mock Abaqus subprocess, without synthesizing absent fields.
    """
    run_rel = override_run_rel or "scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc"
    run_dir = scratch_root / run_rel
    attempt_id = f"pk_exp5_patch_eq_q1_dc_{pbs_id}"
    attempt_dir = run_dir / "attempts" / attempt_id
    attempt_dir.mkdir(parents=True, exist_ok=True)

    guard_py = dc_dir / "n2_execution_guard.py"
    shutil.copy2(dc_dir / "PK_EXP5_PATCH_EQ_Q1.inp", attempt_dir / "PK_EXP5_PATCH_EQ_Q1.inp")
    shutil.copy2(
        dc_dir / "f42_mixed_uel_committed_obstacle_exp_v5.for",
        attempt_dir / "f42_mixed_uel_committed_obstacle_exp_v5.for",
    )
    inp_sha = hashlib.sha256((attempt_dir / "PK_EXP5_PATCH_EQ_Q1.inp").read_bytes()).hexdigest().upper()
    uel_sha = hashlib.sha256((attempt_dir / "f42_mixed_uel_committed_obstacle_exp_v5.for").read_bytes()).hexdigest().upper()

    bind_path = attempt_dir / "M1_G0_DC_BINDING.json"
    bind_path.write_text(json.dumps({
        "reservation_id": "RES-M1G0-EXP5-PATCH-DC-0001",
        "manifest_sha256": manifest_sha256.upper(),
        "job_id": "PK_EXP5_PATCH_EQ_Q1_DC",
        "dc_job": "PK_EXP5_PATCH_EQ_Q1_DC",
        "inp_sha256": inp_sha,
        "uel_sha256": uel_sha,
    }), encoding="utf-8")

    mock_abq = attempt_dir / "mock_abaqus_dc.py"
    mock_abq.write_text(
        "from pathlib import Path\n"
        "Path('PK_EXP5_PATCH_EQ_Q1_DC.dat').write_text("
        "'Abaqus 2023\\n*HEADING: EXP_V5 Method C PK_EXP5_PATCH_EQ_Q1\\n"
        "Job: PK_EXP5_PATCH_EQ_Q1_DC\\nANALYSIS DATACHECK COMPLETE\\n', encoding='utf-8')\n"
        "Path('PK_EXP5_PATCH_EQ_Q1_DC.msg').write_text("
        "'Abaqus 2023\\nFor use by TU Bergakademie Freiberg\\n', encoding='utf-8')\n"
        "print('Checked out license from Flexnet server license.tu-freiberg.de.')\n"
        "print('Abaqus JOB PK_EXP5_PATCH_EQ_Q1_DC COMPLETED')\n",
        encoding="utf-8",
    )

    stdout_log = attempt_dir / "PK_EXP5_PATCH_EQ_Q1_DC_stdout.log"
    sta_path = attempt_dir / "PK_EXP5_PATCH_EQ_Q1_DC.sta"
    exec_rec_path = attempt_dir / "PK_EXP5_PATCH_EQ_Q1_DC_exec_record.json"
    dc_rcpt_path = attempt_dir / "G0_EXP5_DATACHECK_RECEIPT.json"

    import sys as _sys
    wd_res = subprocess.run(
        [
            _sys.executable, str(guard_py), "run-watchdog",
            "--work-dir", str(attempt_dir),
            "--stdout-log", str(stdout_log),
            "--sta-path", str(sta_path),
            "--inactivity-s", "120", "--wall-s", "300",
            "--no-sta-watchdog",
            "--exec-record", str(exec_rec_path),
            "--attempt-id", attempt_id,
            "--reservation-id", "RES-M1G0-EXP5-PATCH-DC-0001",
            "--", _sys.executable, str(mock_abq),
        ],
        cwd=str(attempt_dir), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
    )

    vd_res = subprocess.run(
        [
            _sys.executable, str(guard_py), "verify-datacheck",
            "--attempt-id", attempt_id,
            "--reservation-id", "RES-M1G0-EXP5-PATCH-DC-0001",
            "--attempt-dir", str(attempt_dir),
            "--dc-job", "PK_EXP5_PATCH_EQ_Q1_DC",
            "--dc-dat", str(attempt_dir / "PK_EXP5_PATCH_EQ_Q1_DC.dat"),
            "--dc-msg", str(attempt_dir / "PK_EXP5_PATCH_EQ_Q1_DC.msg"),
            "--dc-stdout", str(stdout_log),
            "--attempt-inp", str(attempt_dir / "PK_EXP5_PATCH_EQ_Q1.inp"),
            "--attempt-uel", str(attempt_dir / "f42_mixed_uel_committed_obstacle_exp_v5.for"),
            "--manifest-sha256", manifest_sha256.upper(),
            "--exec-record", str(exec_rec_path),
            "--expected-inp-sha256", inp_sha,
            "--expected-uel-sha256", uel_sha,
            "--pbs-job-id", pbs_id,
            "--binding-json", str(bind_path),
            "--receipt-out", str(dc_rcpt_path),
        ],
        cwd=str(attempt_dir), stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
    )

    # Emulate PBS tail copy into RUN_DIR for DAT (just like submit_PK_EXP5_PATCH_EQ_Q1_DC.pbs)
    dat_harvest = run_dir / "PK_EXP5_PATCH_EQ_Q1_DC.dat"
    shutil.copy2(attempt_dir / "PK_EXP5_PATCH_EQ_Q1_DC.dat", dat_harvest)
    dat_sha = hashlib.sha256(dat_harvest.read_bytes()).hexdigest().upper()

    sched_p = run_dir / "qstat_xf_terminal.json"
    sched_p.write_text(json.dumps({
        "Job_Id": pbs_id,
        "Job_Name": "PK_EXP5_PATCH_EQ_Q1_DC",
        "job_state": "F",
        "Exit_status": 0,
        "Output_Path": "mmaster02:/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/submit_PK_EXP5_PATCH_EQ_Q1_DC.log",
    }), encoding="utf-8")
    notif_p = run_dir / "notification_terminal.log"
    notif_p.write_text(f"[COMPLETED] job={pbs_id} name=PK_EXP5_PATCH_EQ_Q1_DC exit=0\n", encoding="utf-8")

    return {
        "run_dir": run_dir,
        "attempt_dir": attempt_dir,
        "attempt_id": attempt_id,
        "dat_path": dat_harvest,
        "dat_sha256": dat_sha,
        "sched_path": sched_p,
        "exec_record_path": exec_rec_path,
        "dc_guard_receipt_path": dc_rcpt_path,
        "notification_path": notif_p,
        "watchdog_stdout": wd_res.stdout,
        "verify_dc_stdout": vd_res.stdout,
    }


class TestG0Exp5ControllerClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gate = _load_candidate_gate()

    def test_ps1_ast_zero_errors_and_b45k_rc03_preserved(self):
        for ps1_name in ("Submit-Mode1Batch.ps1", "Invoke-Mode1Execution.ps1", "Invoke-GuardedSsh.ps1"):
            ps1 = CAND_DIR / ps1_name
            cmd = (
                "[System.Management.Automation.Language.Parser]::ParseFile("
                f"'{ps1}', [ref]$null, [ref]$e) | Out-Null; Write-Output $e.Count"
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
            )
            self.assertEqual(int(res.stdout.strip().splitlines()[-1]), 0, ps1_name)

        b45k_man = REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json"
        rc03_man = REPO_ROOT / "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V5.json"
        self.gate.validate_manifest(b45k_man, REPO_ROOT)
        self.gate.validate_manifest(rc03_man, REPO_ROOT)

    def test_g0_genuine_dc_to_solve_terminal_recording_and_g0_r10_adversarial(self):
        dc_man = G0_DIR / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
        sv_man = G0_DIR / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"
        dc_batch, dc_key, _ = self.gate.validate_manifest(dc_man, REPO_ROOT)
        sv_batch, sv_key, _ = self.gate.validate_manifest(sv_man, REPO_ROOT)

        with tempfile.TemporaryDirectory() as td:
            troot = Path(td)
            hpc_dir, tg0 = _build_shadow_repo(troot)
            tdc_man = tg0 / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
            tsv_man = tg0 / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"

            ag_dir = troot / ".agents" / "scripts"
            ag_dir.mkdir(parents=True, exist_ok=True)
            log_file = troot / "mock_ssh_calls.log"
            (troot / ".agents" / "qsub-safety-gate.ps1").write_text(
                'Write-Output \'{"decision":"allow","reason":"mock"}\'\n', encoding="utf-8"
            )
            (ag_dir / "Invoke-GuardedSsh.ps1").write_text(
                "param([string]$RemoteCommand='',[string]$UploadFile='',[string]$RemotePath='')\n"
                f"Add-Content -LiteralPath '{log_file}' -Value $RemoteCommand\n"
                "if($RemoteCommand -match '^qsub '){\n"
                "  if($RemoteCommand -match 'DC'){'1499901.mmaster02'}else{'1499902.mmaster02'}\n"
                "} else { 'OK' }\n",
                encoding="utf-8",
            )

            # 1. Stage-1 DC prepare -> reserve -> Submit-Mode1Batch.ps1 (creates MODE1_BATCH_SUBMISSIONS.json)
            dc_proof = _make_mock_proof(self.gate, tdc_man, dc_batch, "BOOTSTRAP_READY")
            self.assertEqual(self.gate.prepare({"manifest_path": str(tdc_man), "preflight": dc_proof}, root=troot), dc_key)
            r1 = self.gate.reserve(dc_batch["jobs"][0]["command"], root=troot)
            self.assertTrue(str(r1).startswith("RES-M1C3-N2-"))

            ps_dc = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tdc_man), "-Job", "PK_EXP5_PATCH_EQ_Q1_DC"],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
            )
            self.assertIn("1499901.mmaster02", ps_dc.stdout)

            ev_dir = troot / "stage1_harvest"
            prod = run_genuine_g0_producer_offline(ev_dir, tg0 / "dc", dc_key, "1499901.mmaster02")
            dat_p = prod["dat_path"]
            dat_sha = prod["dat_sha256"]
            sched_p = prod["sched_path"]
            ex_p = prod["exec_record_path"]
            dg_p = prod["dc_guard_receipt_path"]
            notif_p = prod["notification_path"]

            # Assert real run-watchdog schema has NO fabricated work_dir or dat_sha256 fields!
            ex_obj = json.loads(ex_p.read_text(encoding="utf-8"))
            self.assertNotIn("work_dir", ex_obj)
            self.assertNotIn("dat_sha256", ex_obj)
            dg_obj = json.loads(dg_p.read_text(encoding="utf-8"))
            self.assertEqual(dg_obj["schema"], "PKG312_R2_N2_DATACHECK_RECEIPT_V1")
            self.assertTrue(dg_obj["passed"])

            # Verify Submit-Mode1Batch.ps1 staged M1_G0_DC_BINDING.json via Invoke-GuardedSsh
            ssh_log = log_file.read_text(encoding="utf-8")
            self.assertIn("M1_G0_DC_BINDING.json", ssh_log)

            # G0-R10 / G0-R10A adversarial checks (MUST reject before genuine recording, leaving Stage-2 blocked!):
            # 0) Missing strict verify-datacheck receipt (even with valid exec_record)
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_p, notification_evidence_path=notif_p,
                    dc_guard_receipt_path=None, root=troot,
                )

            # 1) Valid-looking PBS ID unrelated to MODE1_BATCH_SUBMISSIONS.json
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1999999.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_p, notification_evidence_path=notif_p,
                    dc_guard_receipt_path=dg_p, root=troot,
                )

            # 2) Scheduler terminal not finished (job_state != 'F')
            sched_bad = ev_dir / "qstat_bad.json"
            sched_bad.write_text(json.dumps({"Job_Id": "1499901.mmaster02", "Job_Name": "PK_EXP5_PATCH_EQ_Q1_DC", "job_state": "R", "Exit_status": 0, "Output_Path": "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/log"}), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_bad,
                    exec_record_path=ex_p, notification_evidence_path=notif_p,
                    dc_guard_receipt_path=dg_p, root=troot,
                )

            # 3) Locally manufactured generic DAT without G0 Stage-1 heading signature
            dat_mfg = ev_dir / "mfg.dat"
            dat_mfg.write_bytes(b"FOREIGN BENCHMARK\nANALYSIS DATACHECK COMPLETE\n")
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_mfg, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_p, notification_evidence_path=notif_p,
                    dc_guard_receipt_path=dg_p, root=troot,
                )

            # 4) Unrelated / empty notification evidence
            notif_empty = ev_dir / "empty_notif.log"
            notif_empty.write_text("unrelated job started\n", encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_p, notification_evidence_path=notif_empty,
                    dc_guard_receipt_path=dg_p, root=troot,
                )

            # 5) Mismatched exec_record digest vs verify-datacheck receipt
            ex_tamper = ev_dir / "exec_record_tampered.json"
            ex_mod = dict(ex_obj, wall_s=float(ex_obj.get("wall_s", 0.1)) + 1.0)
            ex_tamper.write_text(json.dumps(ex_mod, indent=2), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_tamper, notification_evidence_path=notif_p,
                    dc_guard_receipt_path=dg_p, root=troot,
                )

            # 6) Incorrect attempt_dir (run outside reserved G0 run_dir/attempts/)
            bad_prod = run_genuine_g0_producer_offline(
                ev_dir / "wrong_dir", tg0 / "dc", dc_key, "1499901.mmaster02",
                override_run_rel="scratchtemp/other/runs/unrelated_dc",
            )
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=bad_prod["dat_path"], scheduler_terminal_path=sched_p,
                    exec_record_path=bad_prod["exec_record_path"],
                    notification_evidence_path=notif_p,
                    dc_guard_receipt_path=bad_prod["dc_guard_receipt_path"], root=troot,
                )

            # Stage-2 remains blocked for every invalid attempt above
            sv_proof_ok = _make_mock_proof(self.gate, tsv_man, sv_batch, "PASS", dat_sha=dat_sha, rcpt_sha="A" * 64)
            self.gate.prepare({"manifest_path": str(tsv_man), "preflight": sv_proof_ok}, root=troot)
            with self.assertRaises(Exception):
                self.gate.reserve(sv_batch["jobs"][0]["command"], root=troot)

            # Genuine matching evidence produces ONE accepted terminal receipt
            rcpt_out = troot / "g0_stage1_terminal_receipt.json"
            rec = self.gate.record_g0_stage1_outcome(
                tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                dat_path=dat_p, scheduler_terminal_path=sched_p,
                exec_record_path=ex_p, notification_evidence_path=notif_p,
                dc_guard_receipt_path=dg_p, receipt_out_path=rcpt_out, root=troot,
            )
            self.assertEqual(rec["dat_sha256"], dat_sha)
            self.assertTrue(rec["submission_receipt_verified"])
            self.assertTrue(rec["scheduler_terminal_verified"])
            self.assertTrue(rec["notification_verified"])

            # 7) Overwrite / replay attempt after Stage-1 already recorded MUST FAIL
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_p, notification_evidence_path=notif_p,
                    dc_guard_receipt_path=dg_p, root=troot,
                )

            # 6) Recomputing receipt_sha256 after tampering pbs_job_id fails Stage-2 MODE1_BATCH_SUBMISSIONS cross-check
            tampered_data = self.gate.read_ledger(troot)
            saved_rec = dict(tampered_data["g0_exp5_stage1_dc"]["PK_EXP5_PATCH_EQ_Q1_DC"])
            fake_rec = dict(saved_rec, pbs_job_id="1499999.mmaster02")
            fake_rec["receipt_sha256"] = self.gate.g0exp5.canonical_stage1_receipt_digest(fake_rec)
            tampered_data["g0_exp5_stage1_dc"]["PK_EXP5_PATCH_EQ_Q1_DC"] = fake_rec
            self.gate.save_ledger(tampered_data, troot)
            with self.assertRaises(Exception):
                self.gate.reserve(sv_batch["jobs"][0]["command"], root=troot)
            tampered_data["g0_exp5_stage1_dc"]["PK_EXP5_PATCH_EQ_Q1_DC"] = saved_rec
            self.gate.save_ledger(tampered_data, troot)

            # Positive Stage-2 SOLVE with authenticated receipt + mocked PowerShell Submit-Mode1Batch execution
            ok_sv_proof = _make_mock_proof(
                self.gate, tsv_man, sv_batch, "PASS",
                dat_sha=rec["dat_sha256"], rcpt_sha=rec["receipt_sha256"],
            )
            self.assertEqual(self.gate.prepare({"manifest_path": str(tsv_man), "preflight": ok_sv_proof}, root=troot), sv_key)
            r2 = self.gate.reserve(sv_batch["jobs"][0]["command"], root=troot)
            self.assertTrue(str(r2).startswith("RES-M1C3-N2-"))

            ps_sv = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tsv_man), "-Job", "PK_EXP5_PATCH_EQ_Q1"],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
            )
            self.assertIn("1499902.mmaster02", ps_sv.stdout)

    def test_g0_r07_adversarial_rejections(self):
        with tempfile.TemporaryDirectory() as td:
            troot = Path(td)
            hpc_dir, tg0 = _build_shadow_repo(troot)
            dc_man = tg0 / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
            sv_man = tg0 / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"

            # EXP_V5 smuggled onto generic adapter fails BOTH gate and Submit-Mode1Batch.ps1
            bad1 = json.loads(sv_man.read_text(encoding="utf-8"))
            bad1["adapter"] = "mode1-qualified-batch-v2"
            bad1["technical_stage"] = "C1-2"
            sv_bad = tg0 / "solve" / "BAD1_MANIFEST.json"
            sv_bad.write_text(json.dumps(bad1), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.validate_manifest(sv_bad, troot)
            ps_smuggle = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(sv_bad), "-Job", "PK_EXP5_PATCH_EQ_Q1"],
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
            )
            self.assertNotEqual(ps_smuggle.returncode, 0)

            # Modified PBS resource request (ncpus=2) fails validation
            pbs_sv = tg0 / "solve" / "submit_PK_EXP5_PATCH_EQ_Q1.pbs"
            pbs_orig = pbs_sv.read_bytes()
            pbs_sv.write_text(pbs_orig.decode("utf-8").replace("ncpus=1", "ncpus=2"), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.validate_manifest(sv_man, troot)
            pbs_sv.write_bytes(pbs_orig)

            # Rehashed altered cb_obstacle_v1.txt fails validation
            ob_txt_p = tg0 / "dc" / "cb_obstacle_v1.txt"
            ob_sha_p = tg0 / "dc" / "cb_obstacle_v1.sha256"
            ob_mod = ob_txt_p.read_bytes().decode("ascii").replace("1 0.5 1", "1 0.0 1").encode("ascii")
            ob_txt_p.write_bytes(ob_mod)
            ob_sha_p.write_text(hashlib.sha256(ob_mod).hexdigest() + "\n", encoding="ascii")
            dc_obj = json.loads(dc_man.read_text(encoding="utf-8"))
            dc_obj["files"]["cb_obstacle_v1.txt"] = hashlib.sha256(ob_mod).hexdigest()
            dc_obj["files"]["cb_obstacle_v1.sha256"] = hashlib.sha256(ob_sha_p.read_bytes()).hexdigest()
            dc_man.write_text(json.dumps(dc_obj), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.validate_manifest(dc_man, troot)

    def test_g0_r11_r12_actual_production_preflight_end_to_end(self):
        """G0-R11 & G0-R12: Exercise the ACTUAL preflight check(payload) function (zero _make_mock_proof!)
        for both G0 stages in isolated scratch directories, mocking ONLY external qstat/bash/sendmail/
        notifications, proving RUN routing, cross-platform Stage-1 receipt transport across deleted
        Windows harvest path -> Linux remote_attempt_dat_path rehash, identical canonical digest on
        both sides, controller readiness, and all negative preflight rejections.
        """
        import copy
        pf = _load_candidate_preflight()
        with tempfile.TemporaryDirectory() as td:
            troot = Path(td)
            hpc_dir, tg0 = _build_shadow_repo(troot)
            tdc_man = tg0 / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
            tsv_man = tg0 / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"
            dc_batch = json.loads(tdc_man.read_text(encoding="utf-8"))
            sv_batch = json.loads(tsv_man.read_text(encoding="utf-8"))
            dc_man_sha = hashlib.sha256(tdc_man.read_bytes()).hexdigest().lower()
            sv_man_sha = hashlib.sha256(tsv_man.read_bytes()).hexdigest().lower()

            # Stage files into scratch-style Linux directories AND create a poison sentinel in default RUN
            scratch_root = troot / "linux_fs"
            default_bad = scratch_root / "scratch9/pr21vyci/runs/mode1_stage_c1_1_nonmatching_transfer"
            default_bad.mkdir(parents=True, exist_ok=True)
            (default_bad / "POISON_SENTINEL.txt").write_text("MUST_NOT_TOUCH\n", encoding="utf-8")

            dc_run_fs = scratch_root / "scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc"
            sv_run_fs = scratch_root / "scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve"
            dc_run_fs.mkdir(parents=True, exist_ok=True)
            sv_run_fs.mkdir(parents=True, exist_ok=True)
            for src_dir, dst_dir in ((tg0 / "dc", dc_run_fs), (tg0 / "solve", sv_run_fs)):
                for item in src_dir.iterdir():
                    if item.is_file():
                        shutil.copy2(item, dst_dir / item.name)

            fake_home = troot / "fake_home"
            cfg_file = fake_home / ".config/adaptive-remeshing/notifications.env"
            cfg_file.parent.mkdir(parents=True, exist_ok=True)
            cfg_file.write_text("TELEGRAM_BOT_TOKEN=mock\nTELEGRAM_CHAT_ID=mock\n", encoding="utf-8")

            ag_dir = troot / ".agents" / "scripts"
            ag_dir.mkdir(parents=True, exist_ok=True)
            log_file = troot / "mock_ssh.log"
            (troot / ".agents" / "qsub-safety-gate.ps1").write_text(
                'Write-Output \'{"decision":"allow","reason":"mock"}\'\n', encoding="utf-8"
            )
            (ag_dir / "Invoke-GuardedSsh.ps1").write_text(
                "param([string]$RemoteCommand='',[string]$UploadFile='',[string]$RemotePath='')\n"
                f"Add-Content -LiteralPath '{log_file}' -Value $RemoteCommand\n"
                "if($RemoteCommand -match '^qsub '){\n"
                "  if($RemoteCommand -match 'DC'){'1499901.mmaster02'}else{'1499902.mmaster02'}\n"
                "} else { 'OK' }\n",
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
                import re as _re
                m = _re.search(r"export CAPTURE=([^\n]+)", body)
                if m:
                    cap_p = Path(m.group(1).strip())
                    if "notify_submitted PREFLIGHT_TEST" in body:
                        cap_p.write_text(
                            "[PREFLIGHT_TEST - SUBMITTED]\n"
                            "[PREFLIGHT_TEST - STARTED]\n"
                            "[PREFLIGHT_TEST - COMPLETED]\n"
                            "[PREFLIGHT_TEST - COMPLETED]\n"
                            "[PREFLIGHT_TEST - FAILED]\n"
                            "[PREFLIGHT_TEST - TERMINATED]\n",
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

            orig_attrs = (
                pf._remote_fs_path, pf._stat_mode, pf.subprocess.run, pf.subprocess.call,
                pf.run_shell, pf.shutil.which, pf.Path.home,
            )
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

                # 1. Stage-1 DC ACTUAL preflight (even BEFORE M1_G0_DC_BINDING.json exists!)
                dc_payload = _payload(dc_batch, tdc_man.name, dc_man_sha)
                dc_proof = pf.check(dc_payload)
                self.assertTrue(dc_proof["passed"])
                self.assertEqual(dc_proof["datacheck_verified"], "BOOTSTRAP_READY")
                self.assertEqual(dc_proof["datachecks"]["PK_EXP5_PATCH_EQ_Q1_DC"]["status"], "BOOTSTRAP_READY")
                self.assertEqual(str(pf.RUN).replace("\\", "/"), str(dc_run_fs).replace("\\", "/"))

                # Feed GENUINE Stage-1 preflight proof into gate.prepare -> reserve -> Submit-Mode1Batch
                self.assertEqual(self.gate.prepare({"manifest_path": str(tdc_man), "preflight": dc_proof}, root=troot), dc_man_sha)
                r1 = self.gate.reserve(dc_batch["jobs"][0]["command"], root=troot)
                self.assertTrue(str(r1).startswith("RES-M1C3-N2-"))
                ps_dc = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                     str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tdc_man), "-Job", "PK_EXP5_PATCH_EQ_Q1_DC"],
                    stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
                )
                self.assertIn("1499901.mmaster02", ps_dc.stdout)

                # Negative Stage-1 preflight checks:
                # a) Wrong G0 run dir
                bad_run_p = _payload(dc_batch, tdc_man.name, dc_man_sha)
                bad_run_p["batch"]["remote_run_dir"] = "/scratchtemp/pr21vyci/runs/mode1_wrong_g0_dir"
                with self.assertRaises(Exception):
                    pf.check(bad_run_p)
                # b) Missing staged file (cb_obstacle_v1.txt)
                ob_saved = (dc_run_fs / "cb_obstacle_v1.txt").read_bytes()
                (dc_run_fs / "cb_obstacle_v1.txt").unlink()
                with self.assertRaises(Exception):
                    pf.check(dc_payload)
                (dc_run_fs / "cb_obstacle_v1.txt").write_bytes(ob_saved)
                # c) Modified manifest hash
                bad_man_p = _payload(dc_batch, tdc_man.name, "0" * 64)
                with self.assertRaises(Exception):
                    pf.check(bad_man_p)

                # 2. Run ACTUAL offline watchdog + verify-datacheck producers in scratch_root
                prod = run_genuine_g0_producer_offline(scratch_root, tg0 / "dc", dc_man_sha, "1499901.mmaster02")

                # Copy DAT to separate Windows-side harvest path (distinct from Linux scratch_root)
                win_harvest = troot / "windows_operator_harvest"
                win_harvest.mkdir(parents=True, exist_ok=True)
                win_dat = win_harvest / "PK_EXP5_PATCH_EQ_Q1_DC.dat"
                shutil.copy2(prod["dat_path"], win_dat)
                local_rcpt = win_harvest / "g0_stage1_terminal_receipt.json"

                # Negative Stage-2 preflight BEFORE receipt staged -> MUST REJECT
                sv_payload = _payload(sv_batch, tsv_man.name, sv_man_sha)
                with self.assertRaises(Exception):
                    pf.check(sv_payload)

                # Record terminal outcome on Windows using Windows local DAT copy
                rec = self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=win_dat, scheduler_terminal_path=prod["sched_path"],
                    exec_record_path=prod["exec_record_path"],
                    notification_evidence_path=prod["notification_path"],
                    dc_guard_receipt_path=prod["dc_guard_receipt_path"],
                    receipt_out_path=local_rcpt, root=troot,
                )
                self.assertEqual(rec["schema"], "G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3")
                self.assertEqual(
                    rec["remote_attempt_dat_path"],
                    "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/attempts/pk_exp5_patch_eq_q1_dc_1499901.mmaster02/PK_EXP5_PATCH_EQ_Q1_DC.dat",
                )

                # Transport UNCHANGED canonical receipt into Stage-2 remote RUN, then DELETE win_dat to prove Linux never uses it!
                shutil.copy2(local_rcpt, sv_run_fs / "g0_stage1_terminal_receipt.json")
                win_dat.unlink()

                # 3. Execute ACTUAL Stage-2 preflight check(sv_payload)
                sv_proof = pf.check(sv_payload)
                self.assertTrue(sv_proof["passed"])
                self.assertEqual(sv_proof["datacheck_verified"], "PASS")
                sv_dc_entry = sv_proof["datachecks"]["PK_EXP5_PATCH_EQ_Q1"]
                self.assertEqual(sv_dc_entry["status"], "PASS")
                self.assertEqual(sv_dc_entry["receipt_sha256"], rec["receipt_sha256"])
                self.assertEqual(sv_dc_entry["dat_sha256"].upper(), rec["dat_sha256"])
                self.assertEqual(str(pf.RUN).replace("\\", "/"), str(sv_run_fs).replace("\\", "/"))

                # Feed GENUINE Stage-2 preflight proof into gate.prepare -> status -> reserve -> Submit-Mode1Batch
                self.assertEqual(self.gate.prepare({"manifest_path": str(tsv_man), "preflight": sv_proof}, root=troot), sv_man_sha)
                sv_st = self.gate.status(sv_man_sha, root=troot)
                self.assertEqual(sv_st["ready_jobs"], ["PK_EXP5_PATCH_EQ_Q1"])
                r2 = self.gate.reserve(sv_batch["jobs"][0]["command"], root=troot)
                self.assertTrue(str(r2).startswith("RES-M1C3-N2-"))
                ps_sv = subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                     str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tsv_man), "-Job", "PK_EXP5_PATCH_EQ_Q1"],
                    stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
                )
                self.assertIn("1499902.mmaster02", ps_sv.stdout)

                # Negative Stage-2 preflight checks (G0-R12):
                att_dat = prod["attempt_dir"] / "PK_EXP5_PATCH_EQ_Q1_DC.dat"
                att_dat_orig = att_dat.read_bytes()
                rcpt_orig_bytes = (sv_run_fs / "g0_stage1_terminal_receipt.json").read_bytes()

                # a) Missing remote attempt DAT (even while top-level RUN_DIR DAT still exists!) -> MUST REJECT
                att_dat.unlink()
                with self.assertRaises(Exception):
                    pf.check(sv_payload)
                att_dat.write_bytes(att_dat_orig)

                # b) Foreign DAT placed in remote attempt dir -> MUST REJECT
                att_dat.write_bytes(b"FOREIGN BENCHMARK\nANALYSIS DATACHECK COMPLETE\n")
                with self.assertRaises(Exception):
                    pf.check(sv_payload)
                att_dat.write_bytes(att_dat_orig)

                # c) Altered attempt_id or dat_sha256 in staged receipt -> MUST REJECT
                bad_rcpt = json.loads(rcpt_orig_bytes.decode("utf-8"))
                bad_rcpt["attempt_id"] = "pk_exp5_patch_eq_q1_dc_1499999.mmaster02"
                (sv_run_fs / "g0_stage1_terminal_receipt.json").write_text(json.dumps(bad_rcpt), encoding="utf-8")
                with self.assertRaises(Exception):
                    pf.check(sv_payload)
                (sv_run_fs / "g0_stage1_terminal_receipt.json").write_bytes(rcpt_orig_bytes)

                # d) Replay attempt on terminal recording -> MUST REJECT
                with self.assertRaises(Exception):
                    self.gate.record_g0_stage1_outcome(
                        tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                        dat_path=prod["dat_path"], scheduler_terminal_path=prod["sched_path"],
                        exec_record_path=prod["exec_record_path"],
                        notification_evidence_path=prod["notification_path"],
                        dc_guard_receipt_path=prod["dc_guard_receipt_path"], root=troot,
                    )
            finally:
                (
                    pf._remote_fs_path, pf._stat_mode, pf.subprocess.run, pf.subprocess.call,
                    pf.run_shell, pf.shutil.which, pf.Path.home,
                ) = orig_attrs

    def test_g0_r14_production_entrypoint_and_actual_guarded_ssh_end_to_end(self):
        """G0-R14: Exercise the ACTUAL Invoke-Mode1Execution.ps1 entrypoint and ACTUAL
        Invoke-GuardedSsh.ps1 upload/command validation (mocking ONLY external scp.exe/ssh.exe
        network binaries via compiled PATH shims and external Linux qstat/bash/sendmail/ifort).
        """
        with tempfile.TemporaryDirectory() as td:
            res = run_g0_r14_production_entrypoint_e2e(Path(td), self.gate)
            self.assertTrue(res["guarded_upload_validation"]["stage1_preflight_allowed"])
            self.assertTrue(res["guarded_upload_validation"]["stage2_preflight_allowed"])
            self.assertTrue(res["guarded_upload_validation"]["stage2_receipt_allowed"])
            self.assertTrue(res["guarded_upload_validation"]["legacy_scratch9_allowed"])
            for neg_k, neg_v in res["guarded_upload_validation"]["negative_rejections"].items():
                self.assertTrue(neg_v["rejected"], (neg_k, neg_v))
            self.assertEqual(res["stage1_entrypoint"]["datacheck_verified"], "BOOTSTRAP_READY")
            self.assertEqual(res["stage1_entrypoint"]["pbs_job_id"], "1499901.mmaster02")
            self.assertEqual(res["stage2_entrypoint"]["datacheck_verified"], "PASS")
            self.assertEqual(res["stage2_entrypoint"]["pbs_job_id"], "1499902.mmaster02")
            self.assertTrue(res["receipt_transport"]["canonical_digests_identical"])
            self.assertTrue(res["receipt_transport"]["uploaded_receipt_bytes_identical"])
            self.assertTrue(res["stage2_once_only_second_call_blocked"])


def _compile_net_shim(csc_exe: Path, out_exe: Path, py_exe: str, handler_py: Path, mode: str) -> None:
    cs_src = out_exe.with_suffix(".cs")
    cs_src.write_text(
        "using System;\n"
        "using System.Diagnostics;\n"
        "using System.Text;\n"
        "class Program {\n"
        "  static int Main(string[] args) {\n"
        "    var sb = new StringBuilder();\n"
        f"    sb.Append(\"\\\"{str(handler_py).replace(chr(92), chr(92)*2)}\\\" {mode}\");\n"
        "    foreach (var a in args) {\n"
        "      sb.Append(' ');\n"
        "      sb.Append(Convert.ToBase64String(Encoding.UTF8.GetBytes(a)));\n"
        "    }\n"
        f"    var psi = new ProcessStartInfo(\"{py_exe.replace(chr(92), chr(92)*2)}\", sb.ToString());\n"
        "    psi.UseShellExecute = false;\n"
        "    var p = Process.Start(psi);\n"
        "    p.WaitForExit();\n"
        "    return p.ExitCode;\n"
        "  }\n"
        "}\n",
        encoding="utf-8",
    )
    subprocess.run(
        [str(csc_exe), "/nologo", "/optimize+", f"/out:{out_exe}", str(cs_src)],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
    )


def run_g0_r14_production_entrypoint_e2e(troot: Path, gate_mod=None) -> dict:
    """Reusable G0-R14 runner exercising ACTUAL Invoke-Mode1Execution.ps1 + Invoke-GuardedSsh.ps1
    + preflight_package49_authorization.py + mode1_execution_gate.py + Submit-Mode1Batch.ps1 +
    n2_execution_guard.py with ONLY external scp.exe/ssh.exe and Linux qstat/sendmail mocked.
    """
    import os
    import sys

    if gate_mod is None:
        gate_mod = _load_candidate_gate()

    hpc_dir, tg0 = _build_shadow_repo(troot)
    shutil.copy2(CAND_DIR / "Invoke-Mode1Execution.ps1", hpc_dir / "Invoke-Mode1Execution.ps1")
    ag_dir = troot / ".agents" / "scripts"
    ag_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(CAND_DIR / "Invoke-GuardedSsh.ps1", ag_dir / "Invoke-GuardedSsh.ps1")

    # Wire qsub-safety-gate.ps1 directly to shadow mode1_execution_gate.py --command64 (real reserve()!)
    (troot / ".agents" / "qsub-safety-gate.ps1").write_text(
        "$raw = ($input | Out-String).Trim()\n"
        "$obj = $raw | ConvertFrom-Json\n"
        "$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes([string]$obj.toolCall.args.CommandLine))\n"
        f"$py = '{sys.executable}'\n"
        f"$gate = '{hpc_dir / 'mode1_execution_gate.py'}'\n"
        "& $py $gate --command64 $b64\n",
        encoding="utf-8",
    )

    scratch_root = troot / "linux_fs"
    dc_run_fs = scratch_root / "scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc"
    sv_run_fs = scratch_root / "scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve"
    dc_run_fs.mkdir(parents=True, exist_ok=True)
    sv_run_fs.mkdir(parents=True, exist_ok=True)
    for src_dir, dst_dir in ((tg0 / "dc", dc_run_fs), (tg0 / "solve", sv_run_fs)):
        for item in src_dir.iterdir():
            if item.is_file():
                shutil.copy2(item, dst_dir / item.name)

    fake_home = troot / "fake_home"
    (fake_home / ".ssh").mkdir(parents=True, exist_ok=True)
    fake_cfg = fake_home / ".ssh" / "codex_config"
    fake_cfg.write_text("Host tu_freiberg\n  HostName mock.local\n", encoding="utf-8")
    cfg_notif = fake_home / ".config/adaptive-remeshing/notifications.env"
    cfg_notif.parent.mkdir(parents=True, exist_ok=True)
    cfg_notif.write_text("TELEGRAM_BOT_TOKEN=mock\nTELEGRAM_CHAT_ID=mock\n", encoding="utf-8")

    transport_log = troot / "mock_net_transport.jsonl"
    handler_py = troot / "mock_net_transport.py"
    handler_py.write_text(
        "import base64, gzip, importlib.util, json, os, re, shutil, subprocess, sys\n"
        "from pathlib import Path\n"
        f"SCRATCH = Path(r'{scratch_root}')\n"
        f"FAKE_HOME = Path(r'{fake_home}')\n"
        f"LOG = Path(r'{transport_log}')\n"
        "mode = sys.argv[1]\n"
        "args = [base64.b64decode(a).decode('utf-8') for a in sys.argv[2:]]\n"
        "with LOG.open('a', encoding='utf-8') as lf:\n"
        "    lf.write(json.dumps({'mode': mode, 'args': args}) + '\\n')\n"
        "if mode == 'scp':\n"
        "    src = Path(args[-2])\n"
        "    dst_spec = args[-1]\n"
        "    _, rpath = dst_spec.split(':', 1)\n"
        "    dst = SCRATCH / rpath.lstrip('/')\n"
        "    dst.parent.mkdir(parents=True, exist_ok=True)\n"
        "    shutil.copy2(src, dst)\n"
        "    sys.exit(0)\n"
        "if mode == 'ssh':\n"
        "    rcmd = args[-1]\n"
        "    m_t = re.match(r'^timeout\\s+--preserve-status\\s+\\d+s\\s+(.*)$', rcmd, re.S)\n"
        "    inner = m_t.group(1) if m_t else rcmd\n"
        "    if inner.startswith('qsub '):\n"
        "        print('1499901.mmaster02' if '_DC.pbs' in inner else '1499902.mmaster02')\n"
        "        sys.exit(0)\n"
        "    m_pf = re.match(r'^python3\\s+(/scratchtemp/\\S+/preflight_package49_authorization\\.py)\\s+(\\S+)$', inner)\n"
        "    if m_pf:\n"
        "        pf_path = SCRATCH / m_pf.group(1).lstrip('/')\n"
        "        data = base64.b64decode(m_pf.group(2), validate=True)\n"
        "        payload = json.loads(gzip.decompress(data) if data.startswith(b'\\x1f\\x8b') else data)\n"
        "        spec = importlib.util.spec_from_file_location('staged_pf', str(pf_path))\n"
        "        pf = importlib.util.module_from_spec(spec)\n"
        "        spec.loader.exec_module(pf)\n"
        "        class _P:\n"
        "            def __init__(self, rc, out): self.returncode, self.stdout, self.stderr = rc, out, ''\n"
        "        pf._remote_fs_path = lambda p: SCRATCH / p.lstrip('/')\n"
        "        pf._stat_mode = lambda p: 0o600\n"
        "        pf.shutil.which = lambda n: '/usr/sbin/sendmail' if n == 'sendmail' else None\n"
        "        pf.Path.home = classmethod(lambda cls: FAKE_HOME)\n"
        "        pf.subprocess.call = lambda cmd, *a, **k: 0 if (isinstance(cmd, (list, tuple)) and cmd[:2] == ['bash', '-n']) else 1\n"
        "        def _sr(cmd, *a, **k):\n"
        "            if isinstance(cmd, (list, tuple)) and cmd and cmd[0] == 'qstat':\n"
        "                if len(cmd) >= 2 and cmd[1] == '-Qf':\n"
        "                    return _P(0, 'Queue: entry_imfdfkmq\\nqueue_type = Route\\nroute_destinations = normal_imfdfkmq\\nenabled = True\\nstarted = True\\n')\n"
        "                return _P(0, 'Job Id: 1429182.mmaster02\\n    job_state = R\\n')\n"
        "            raise RuntimeError(f'unexpected cmd {cmd!r}')\n"
        "        pf.subprocess.run = _sr\n"
        "        def _rs(body, expected_status=0):\n"
        "            mc = re.search(r'export CAPTURE=([^\\n]+)', body)\n"
        "            if mc:\n"
        "                cp = Path(mc.group(1).strip())\n"
        "                if 'notify_submitted PREFLIGHT_TEST' in body:\n"
        "                    cp.write_text('[PREFLIGHT_TEST - SUBMITTED]\\n[PREFLIGHT_TEST - STARTED]\\n[PREFLIGHT_TEST - COMPLETED]\\n[PREFLIGHT_TEST - COMPLETED]\\n[PREFLIGHT_TEST - FAILED]\\n[PREFLIGHT_TEST - TERMINATED]\\n', encoding='utf-8')\n"
        "                elif expected_status == 0: cp.write_text('[PREFLIGHT_TEST - COMPLETED]\\n', encoding='utf-8')\n"
        "                elif expected_status == 1: cp.write_text('[PREFLIGHT_TEST - FAILED]\\n', encoding='utf-8')\n"
        "                elif expected_status == 143: cp.write_text('[PREFLIGHT_TEST - TERMINATED]\\n', encoding='utf-8')\n"
        "                return ''\n"
        "            return '/opt/intel/ifort'\n"
        "        pf.run_shell = _rs\n"
        "        try:\n"
        "            print(json.dumps(pf.check(payload)))\n"
        "            sys.exit(0)\n"
        "        except Exception as exc:\n"
        "            print(json.dumps({'passed': False, 'reason': str(exc)}))\n"
        "            sys.exit(1)\n"
        "    m_py = re.match(r\"^python3\\s+-c\\s+'import base64,(?:pathlib,)?sys;exec\\(base64\\.b64decode\\(sys\\.argv\\.pop\\(1\\)\\)\\)'\\s+(\\S+)\\s+(\\S+)\\s+(\\S+)$\", inner)\n"
        "    if m_py:\n"
        "        dst = SCRATCH / m_py.group(2).lstrip('/')\n"
        "        dst.parent.mkdir(parents=True, exist_ok=True)\n"
        "        dst.write_bytes(base64.b64decode(m_py.group(3)))\n"
        "        print('STAGED_OK')\n"
        "        sys.exit(0)\n"
        "    if 'notify_mode1_submitted.sh' in inner:\n"
        "        print('NOTIFY_SUBMITTED_OK')\n"
        "        sys.exit(0)\n"
        "    print('MOCK_SSH_OK')\n"
        "    sys.exit(0)\n"
        "sys.exit(2)\n",
        encoding="utf-8",
    )

    csc = Path(r"C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe")
    fake_bin = troot / "fake_bin"
    fake_bin.mkdir(parents=True, exist_ok=True)
    _compile_net_shim(csc, fake_bin / "scp.exe", sys.executable, handler_py, "scp")
    _compile_net_shim(csc, fake_bin / "ssh.exe", sys.executable, handler_py, "ssh")

    env = dict(os.environ)
    env["PATH"] = str(fake_bin) + os.pathsep + env.get("PATH", "")
    env["USERPROFILE"] = str(fake_home)
    env.pop("ADAPTIVE_REMESHING_OFFLINE_MODE", None)
    env.pop("OFFLINE_RESEARCH_ONLY", None)

    guarded_ps1 = ag_dir / "Invoke-GuardedSsh.ps1"
    pf_local = hpc_dir / "preflight_package49_authorization.py"

    def _run_upload(src_file: Path, remote_dest: str, extra_env: dict | None = None):
        e = dict(env)
        if extra_env:
            e.update(extra_env)
        return subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(guarded_ps1),
             "-UploadFile", str(src_file), "-RemotePath", remote_dest, "-ConfigPath", str(fake_cfg)],
            cwd=str(troot), env=e, stdin=subprocess.DEVNULL, capture_output=True, text=True,
        )

    # 1. Direct actual Invoke-GuardedSsh.ps1 upload validation (positive & negative)
    u_dc = _run_upload(pf_local, "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/preflight_package49_authorization.py")
    u_sv = _run_upload(pf_local, "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve/preflight_package49_authorization.py")
    dummy_rcpt = troot / "project_coordination" / "dummy_rcpt_check.json"
    dummy_rcpt.write_text("{}\n", encoding="utf-8")
    u_rcpt = _run_upload(dummy_rcpt, "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_solve/g0_stage1_terminal_receipt.json")
    (sv_run_fs / "g0_stage1_terminal_receipt.json").unlink(missing_ok=True)
    dummy_rcpt.unlink()
    u_leg = _run_upload(pf_local, "/scratch9/pr21vyci/runs/mode1_legacy_case/preflight_package49_authorization.py")

    outside_dir = troot.parent / f"outside_ws_{troot.name}"
    outside_dir.mkdir(parents=True, exist_ok=True)
    outside_file = outside_dir / "escape.txt"
    outside_file.write_text("nope\n", encoding="utf-8")
    try:
        neg_cases = {
            "unrelated_scratchtemp_dir": _run_upload(pf_local, "/scratchtemp/pr21vyci/runs/mode1_unrelated/preflight_package49_authorization.py"),
            "unregistered_file_in_g0_dc": _run_upload(pf_local, "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/evil.sh"),
            "stage2_receipt_blocked_in_stage1_dir": _run_upload(pf_local, "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/g0_stage1_terminal_receipt.json"),
            "path_traversal": _run_upload(pf_local, "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/../mode1_other/preflight_package49_authorization.py"),
            "outside_workspace_file": _run_upload(outside_file, "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/preflight_package49_authorization.py"),
            "offline_mode_blocked": _run_upload(pf_local, "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/preflight_package49_authorization.py", {"ADAPTIVE_REMESHING_OFFLINE_MODE": "1"}),
        }
    finally:
        shutil.rmtree(outside_dir, ignore_errors=True)

    # 2. Actual Invoke-Mode1Execution.ps1 Stage-1 DC end-to-end
    tdc_man = tg0 / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
    tsv_man = tg0 / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"
    dc_man_sha = hashlib.sha256(tdc_man.read_bytes()).hexdigest().lower()
    dc_pf_report = tg0 / "dc" / "stage1_preflight_proof.json"
    sv_pf_report = tg0 / "solve" / "stage2_preflight_proof.json"
    exec_ps1 = hpc_dir / "Invoke-Mode1Execution.ps1"

    p_dc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(exec_ps1),
         "-ManifestPath", str(tdc_man), "-PreflightReport", str(dc_pf_report)],
        cwd=str(troot), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
    )
    dc_proof_out = json.loads(dc_pf_report.read_text(encoding="utf-8"))

    # 3. Genuine offline Stage-1 execution (n2_execution_guard.py) + Windows harvest -> V3 receipt -> delete Windows harvest
    prod = run_genuine_g0_producer_offline(scratch_root, tg0 / "dc", dc_man_sha, "1499901.mmaster02")
    win_harvest = troot / "windows_operator_harvest"
    win_harvest.mkdir(parents=True, exist_ok=True)
    win_dat = win_harvest / "PK_EXP5_PATCH_EQ_Q1_DC.dat"
    shutil.copy2(prod["dat_path"], win_dat)
    local_rcpt = troot / "project_coordination" / "g0_stage1_terminal_receipt.json"
    rec = gate_mod.record_g0_stage1_outcome(
        tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
        dat_path=win_dat, scheduler_terminal_path=prod["sched_path"],
        exec_record_path=prod["exec_record_path"], notification_evidence_path=prod["notification_path"],
        dc_guard_receipt_path=prod["dc_guard_receipt_path"], receipt_out_path=local_rcpt, root=troot,
    )
    win_dat.unlink()
    local_rcpt_sha = hashlib.sha256(local_rcpt.read_bytes()).hexdigest().upper()

    # 4. Actual Invoke-Mode1Execution.ps1 Stage-2 SOLVE end-to-end (stages unchanged V3 receipt via Invoke-GuardedSsh!)
    p_sv = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(exec_ps1),
         "-ManifestPath", str(tsv_man), "-PreflightReport", str(sv_pf_report)],
        cwd=str(troot), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
    )
    sv_proof_out = json.loads(sv_pf_report.read_text(encoding="utf-8"))
    uploaded_rcpt_sha = hashlib.sha256((sv_run_fs / "g0_stage1_terminal_receipt.json").read_bytes()).hexdigest().upper()

    # 5. Once-only verification: second Invoke-Mode1Execution.ps1 on Stage-2 MUST emit NO_NEW_JOB_READY
    p_sv2 = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(exec_ps1),
         "-ManifestPath", str(tsv_man)],
        cwd=str(troot), env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
    )
    subs = json.loads((troot / "project_coordination" / "MODE1_BATCH_SUBMISSIONS.json").read_text(encoding="utf-8"))
    sv_man_sha = hashlib.sha256(tsv_man.read_bytes()).hexdigest().lower()

    return {
        "guarded_upload_validation": {
            "stage1_preflight_allowed": u_dc.returncode == 0 and "GUARDED_UPLOAD_COMPLETE" in u_dc.stdout,
            "stage2_preflight_allowed": u_sv.returncode == 0 and "GUARDED_UPLOAD_COMPLETE" in u_sv.stdout,
            "stage2_receipt_allowed": u_rcpt.returncode == 0 and "GUARDED_UPLOAD_COMPLETE" in u_rcpt.stdout,
            "legacy_scratch9_allowed": u_leg.returncode == 0 and "GUARDED_UPLOAD_COMPLETE" in u_leg.stdout,
            "negative_rejections": {
                k: {"rejected": v.returncode != 0, "exit_code": v.returncode, "err_snippet": (v.stderr or v.stdout).strip()[:160]}
                for k, v in neg_cases.items()
            },
        },
        "stage1_entrypoint": {
            "stdout": p_dc.stdout.strip(),
            "datacheck_verified": dc_proof_out["datacheck_verified"],
            "pbs_job_id": subs[dc_man_sha]["PK_EXP5_PATCH_EQ_Q1_DC"]["pbs_job_id"],
            "proof_datachecks": dc_proof_out["datachecks"],
        },
        "receipt_transport": {
            "schema": rec["schema"],
            "local_receipt_file_sha256": local_rcpt_sha,
            "remote_staged_receipt_file_sha256": uploaded_rcpt_sha,
            "uploaded_receipt_bytes_identical": local_rcpt_sha == uploaded_rcpt_sha,
            "controller_canonical_receipt_sha256": rec["receipt_sha256"],
            "remote_preflight_receipt_sha256": sv_proof_out["datachecks"]["PK_EXP5_PATCH_EQ_Q1"]["receipt_sha256"],
            "canonical_digests_identical": rec["receipt_sha256"] == sv_proof_out["datachecks"]["PK_EXP5_PATCH_EQ_Q1"]["receipt_sha256"],
            "dat_sha256": rec["dat_sha256"],
            "remote_attempt_dat_path": rec["remote_attempt_dat_path"],
            "windows_local_harvest_deleted_before_stage2": True,
        },
        "stage2_entrypoint": {
            "stdout": p_sv.stdout.strip(),
            "datacheck_verified": sv_proof_out["datacheck_verified"],
            "pbs_job_id": subs[sv_man_sha]["PK_EXP5_PATCH_EQ_Q1"]["pbs_job_id"],
            "proof_datachecks": sv_proof_out["datachecks"],
        },
        "stage2_once_only_second_call_stdout": p_sv2.stdout.strip(),
        "stage2_once_only_second_call_blocked": "NO_NEW_JOB_READY" in p_sv2.stdout,
    }


class TestG0Exp5R1ControllerClosure(unittest.TestCase):
    """Verify G0 R1 (EXP_V5_R1 40D3803C + U3 output channel) closure & cross-profile isolation."""

    def setUp(self):
        self.r1_root = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_hanging_patch_q1"
        self.r1_dc_man = self.r1_root / "dc" / "M1_EXP5R1_PATCH_EQ_Q1_DC_MANIFEST.json"
        self.r1_sv_man = self.r1_root / "solve" / "M1_EXP5R1_PATCH_EQ_Q1_MANIFEST.json"
        spec = importlib.util.spec_from_file_location("cand_trust_r1", str(CAND_DIR / "exp_v5_g0_patch_trust_root.py"))
        self.trust = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.trust)
        self.gate = _load_candidate_gate()

    def test_r1_deck_u3_channel_and_no_inactive_warnings(self):
        inp_txt = (self.r1_root / "dc" / "PK_EXP5R1_PATCH_EQ_Q1.inp").read_text(encoding="utf-8")
        self.assertIn("U1, U2, U3", inp_txt)
        self.assertNotIn("UR3", inp_txt)
        self.assertNotIn("U, UR", inp_txt)
        self.assertNotIn("N_RP, 1, 1, 0.0", inp_txt)
        self.assertEqual(sum(1 for ln in inp_txt.splitlines() if ln.strip() == "*EQUATION"), 9)
        self.assertEqual(
            hashlib.sha256((self.r1_root / "dc" / "PK_EXP5R1_PATCH_EQ_Q1.inp").read_bytes()).hexdigest(),
            hashlib.sha256((self.r1_root / "solve" / "PK_EXP5R1_PATCH_EQ_Q1.inp").read_bytes()).hexdigest(),
        )

    def test_r1_manifests_validate_and_isolate_from_historical_g0(self):
        for mp, expected_stage in ((self.r1_dc_man, 1), (self.r1_sv_man, 2)):
            batch = json.loads(mp.read_text(encoding="utf-8"))
            prof = self.trust.validate_g0_manifest(batch, batch["files"], batch["jobs"][0], mp)
            self.assertEqual(prof["stage"], expected_stage)

        # Cross-profile isolation: historical G0 receipt CANNOT unlock G0 R1 Stage-2 SOLVE
        sv_batch = json.loads(self.r1_sv_man.read_text(encoding="utf-8"))
        fake_hist_data = {
            "g0_exp5_reservations": {},
            "g0_exp5_stage1_dc": {
                "PK_EXP5_PATCH_EQ_Q1_DC": {
                    "schema": "G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3",
                    "contract_id": "EXP_V5_G0_PATCH_DC_EXACT_BINDING_V1",
                    "exit_status": 0,
                    "datacheck_complete": True,
                }
            },
        }
        with self.assertRaisesRegex(ValueError, "Missing Stage-1 terminal receipt record for PK_EXP5R1_PATCH_EQ_Q1_DC"):
            self.trust.assert_g0_dependency_ready(sv_batch, fake_hist_data)

    def test_r1_guarded_ssh_upload_allowlist_and_cross_version_rejection(self):
        cand_ssh = CAND_DIR / "Invoke-GuardedSsh.ps1"
        txt = cand_ssh.read_text(encoding="utf-8")
        self.assertIn("mode1_exp5r1_patch_eq_q1_dc", txt)
        self.assertIn("mode1_exp5r1_patch_eq_q1_solve", txt)
        self.assertIn("f42_mixed_uel_committed_obstacle_exp_v5_r1", txt)
        # Verify AST zero errors on all 3 candidate PS1 scripts
        for ps_name in ("Submit-Mode1Batch.ps1", "Invoke-Mode1Execution.ps1", "Invoke-GuardedSsh.ps1"):
            ps_path = CAND_DIR / ps_name
            r = subprocess.run(
                [
                    "powershell", "-NoProfile", "-Command",
                    f"$e=$null; [void][System.Management.Automation.Language.Parser]::ParseFile('{ps_path}', [ref]$null, [ref]$e); if($e.Count -gt 0){{ throw ($e | Out-String) }}; Write-Output 'AST_OK'",
                ],
                stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
            )
            self.assertIn("AST_OK", r.stdout)

    def test_r1_preflight_stage1_and_stage2_cross_profile_isolation(self):
        pf_mod = _load_candidate_preflight()
        self.assertIn("EXP_V5_R1_G0_PATCH_DC_EXACT_BINDING_V1", pf_mod.G0_EXP5_PREFLIGHT_PROFILES)
        self.assertIn("EXP_V5_R1_G0_PATCH_SOLVE_EXACT_BINDING_V1", pf_mod.G0_EXP5_PREFLIGHT_PROFILES)
        dc_pf = pf_mod.G0_EXP5_PREFLIGHT_PROFILES["EXP_V5_R1_G0_PATCH_DC_EXACT_BINDING_V1"]
        sv_pf = pf_mod.G0_EXP5_PREFLIGHT_PROFILES["EXP_V5_R1_G0_PATCH_SOLVE_EXACT_BINDING_V1"]
        self.assertEqual(dc_pf["manifest_sha"], hashlib.sha256(self.r1_dc_man.read_bytes()).hexdigest().upper())
        self.assertEqual(sv_pf["manifest_sha"], hashlib.sha256(self.r1_sv_man.read_bytes()).hexdigest().upper())
        self.assertEqual(sv_pf["dc_manifest_sha"], dc_pf["manifest_sha"])
        self.assertEqual(sv_pf["dc_job"], "PK_EXP5R1_PATCH_EQ_Q1_DC")

    def test_r1_real_abaqus_dat_heading_and_pbs_finished_log_without_dc_suffix(self):
        """Real Abaqus 2023 .dat writes *HEADING (without _DC suffix) and PBS log writes <JOB>_FINISHED without [NOTIFICATION] WARNING."""
        with tempfile.TemporaryDirectory() as td:
            troot = Path(td)
            (troot / "project_coordination").mkdir(parents=True)
            man_sha = hashlib.sha256(self.r1_dc_man.read_bytes()).hexdigest().lower()
            man_obj = json.loads(self.r1_dc_man.read_text(encoding="utf-8"))
            cmd_sha = man_obj["jobs"][0]["command_sha256"]
            ctrl_res = "RES-M1G0-TEST-R1-DC"
            pbs_id = "1429275.mmaster02"
            att_id = f"pk_exp5r1_patch_eq_q1_dc_{pbs_id}"
            rdir = "/scratchtemp/pr21vyci/runs/mode1_exp5r1_patch_eq_q1_dc"
            data = {
                "batches": {man_sha: {"reservations": {"PK_EXP5R1_PATCH_EQ_Q1_DC": ctrl_res}}},
                "g0_exp5_reservations": {"RES-M1G0-EXP5R1-PATCH-DC-0001": {"manifest_sha256": man_sha, "controller_res_id": ctrl_res}},
            }
            (troot / "project_coordination" / "MODE1_BATCH_SUBMISSIONS.json").write_text(
                json.dumps({man_sha: {"PK_EXP5R1_PATCH_EQ_Q1_DC": {"pbs_job_id": pbs_id, "reservation_id": ctrl_res, "command_sha256": cmd_sha}}}),
                encoding="utf-8",
            )
            # Real Abaqus .dat contains *HEADING without _DC suffix
            dat_p = troot / "PK_EXP5R1_PATCH_EQ_Q1_DC.dat"
            dat_p.write_text(" *HEADING\n EXP_V5_R1 Method C PK_EXP5R1_PATCH_EQ_Q1\n ANALYSIS DATACHECK COMPLETE\n", encoding="utf-8")
            dat_sha = hashlib.sha256(dat_p.read_bytes()).hexdigest().upper()
            stdout_sha = "A" * 64
            ex_p = troot / "exec.json"
            ex_p.write_text(json.dumps({
                "attempt_id": att_id, "reservation_id": "RES-M1G0-EXP5R1-PATCH-DC-0001",
                "returncode": 0, "solver_process_exited": True, "descendants_verified_dead": True,
                "timed_out_reason": None, "stdout_sha256": stdout_sha,
            }), encoding="utf-8")
            ex_sha = hashlib.sha256(ex_p.read_bytes()).hexdigest().upper()
            dg_p = troot / "guard.json"
            dg_p.write_text(json.dumps({
                "schema": "PKG312_R2_N2_DATACHECK_RECEIPT_V1", "passed": True, "dc_rc": 0,
                "solver_process_exited": True, "timed_out_reason": None,
                "dc_job": "PK_EXP5R1_PATCH_EQ_Q1_DC", "reservation_id": "RES-M1G0-EXP5R1-PATCH-DC-0001",
                "pbs_job_id": pbs_id, "attempt_id": att_id, "attempt_dir": f"{rdir}/attempts/{att_id}",
                "dc_dat_path": f"{rdir}/attempts/{att_id}/PK_EXP5R1_PATCH_EQ_Q1_DC.dat",
                "manifest_sha256": man_sha.upper(), "inp_sha256": man_obj["launched_deck_sha256"],
                "uel_sha256": man_obj["uel_sha256"], "exec_record_sha256": ex_sha,
                "stdout_sha256": stdout_sha, "dat_sha256": dat_sha,
            }), encoding="utf-8")
            sched_p = troot / "qstat.json"
            sched_p.write_text(json.dumps({
                "Job_Id": pbs_id, "Job_Name": "PK_EXP5R1_PATCH_EQ_Q1_DC", "job_state": "F",
                "Exit_status": 0, "Output_Path": f"mlogin01:{rdir}/submit_PK_EXP5R1_PATCH_EQ_Q1_DC.log",
            }), encoding="utf-8")
            # Negative: warning-bearing PBS log MUST still be rejected
            bad_notif = troot / "bad_submit.log"
            bad_notif.write_text(f"{pbs_id}\n[NOTIFICATION] WARNING: Telegram API delivery failed\nPK_EXP5R1_PATCH_EQ_Q1_DC_FINISHED\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "notification evidence"):
                self.trust.record_g0_stage1_terminal_outcome(
                    dict(data), troot, self.r1_dc_man, pbs_id, 0, dat_p, sched_p, ex_p, bad_notif, dg_p
                )
            # Positive: clean warning-free PBS log + real heading-only DAT succeeds
            good_notif = troot / "good_submit.log"
            good_notif.write_text(f"{pbs_id}\nPK_EXP5R1_PATCH_EQ_Q1_DC_FINISHED\n", encoding="utf-8")
            rec = self.trust.record_g0_stage1_terminal_outcome(
                data, troot, self.r1_dc_man, pbs_id, 0, dat_p, sched_p, ex_p, good_notif, dg_p
            )
            self.assertEqual(rec["schema"], "G0_EXP5_STAGE1_TERMINAL_RECEIPT_V3")
            self.assertEqual(rec["job"], "PK_EXP5R1_PATCH_EQ_Q1_DC")
            self.assertEqual(rec["pbs_job_id"], pbs_id)


if __name__ == "__main__":
    unittest.main(verbosity=2)
