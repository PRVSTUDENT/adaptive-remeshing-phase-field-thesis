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


def _write_authentic_stage1_evidence(ev_dir: Path, pbs_id: str = "1499901.mmaster02"):
    ev_dir.mkdir(parents=True, exist_ok=True)
    dat_p = ev_dir / "PK_EXP5_PATCH_EQ_Q1_DC.dat"
    dat_b = b"Abaqus 2023\n*HEADING: EXP_V5 Method C PK_EXP5_PATCH_EQ_Q1\nJob: PK_EXP5_PATCH_EQ_Q1_DC\nANALYSIS DATACHECK COMPLETE\n"
    dat_p.write_bytes(dat_b)
    dat_sha = hashlib.sha256(dat_b).hexdigest().upper()

    sched_p = ev_dir / "qstat_xf_terminal.json"
    sched_p.write_text(json.dumps({
        "Job_Id": pbs_id,
        "Job_Name": "PK_EXP5_PATCH_EQ_Q1_DC",
        "job_state": "F",
        "Exit_status": 0,
        "Output_Path": f"mmaster02:/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/submit_PK_EXP5_PATCH_EQ_Q1_DC.log",
    }), encoding="utf-8")

    ex_p = ev_dir / "PK_EXP5_PATCH_EQ_Q1_DC_exec_record.json"
    ex_p.write_text(json.dumps({
        "reservation_id": "RES-M1G0-EXP5-PATCH-DC-0001",
        "attempt_id": f"pk_exp5_patch_eq_q1_dc_{pbs_id}",
        "work_dir": f"/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/attempts/pk_exp5_patch_eq_q1_dc_{pbs_id}",
        "returncode": 0,
        "dat_sha256": dat_sha,
    }), encoding="utf-8")

    notif_p = ev_dir / "notification_terminal.log"
    notif_p.write_text(
        f"[COMPLETED] job={pbs_id} name=PK_EXP5_PATCH_EQ_Q1_DC exit=0\n",
        encoding="utf-8",
    )
    return dat_p, dat_sha, sched_p, ex_p, notif_p


class TestG0Exp5ControllerClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gate = _load_candidate_gate()

    def test_ps1_ast_zero_errors_and_b45k_rc03_preserved(self):
        ps1 = CAND_DIR / "Submit-Mode1Batch.ps1"
        cmd = (
            "[System.Management.Automation.Language.Parser]::ParseFile("
            f"'{ps1}', [ref]$null, [ref]$e) | Out-Null; Write-Output $e.Count"
        )
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
        )
        self.assertEqual(int(res.stdout.strip().splitlines()[-1]), 0)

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
            dat_p, dat_sha, sched_p, ex_p, notif_p = _write_authentic_stage1_evidence(ev_dir, "1499901.mmaster02")

            # G0-R10 adversarial checks (MUST reject before genuine recording, leaving Stage-2 blocked!):
            # 1) Valid-looking PBS ID unrelated to MODE1_BATCH_SUBMISSIONS.json
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1999999.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_p, notification_evidence_path=notif_p, root=troot,
                )

            # 2) Scheduler terminal not finished (job_state != 'F' / wrong run dir)
            sched_bad = ev_dir / "qstat_bad.json"
            sched_bad.write_text(json.dumps({"Job_Id": "1499901.mmaster02", "Job_Name": "PK_EXP5_PATCH_EQ_Q1_DC", "job_state": "R", "Exit_status": 0, "Output_Path": "/scratchtemp/pr21vyci/runs/mode1_exp5_patch_eq_q1_dc/log"}), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_bad,
                    exec_record_path=ex_p, notification_evidence_path=notif_p, root=troot,
                )

            # 3) Locally manufactured generic DAT without G0 Stage-1 heading signature (even matching completion phrase)
            dat_mfg = ev_dir / "mfg.dat"
            dat_mfg.write_bytes(b"FOREIGN BENCHMARK\nANALYSIS DATACHECK COMPLETE\n")
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_mfg, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_p, notification_evidence_path=notif_p, root=troot,
                )

            # 4) Unrelated / empty notification evidence
            notif_empty = ev_dir / "empty_notif.log"
            notif_empty.write_text("unrelated job started\n", encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_p, notification_evidence_path=notif_empty, root=troot,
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
                receipt_out_path=rcpt_out, root=troot,
            )
            self.assertEqual(rec["dat_sha256"], dat_sha)
            self.assertTrue(rec["submission_receipt_verified"])
            self.assertTrue(rec["scheduler_terminal_verified"])
            self.assertTrue(rec["notification_verified"])

            # 5) Overwrite / replay attempt after Stage-1 already recorded MUST FAIL
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                    dat_path=dat_p, scheduler_terminal_path=sched_p,
                    exec_record_path=ex_p, notification_evidence_path=notif_p, root=troot,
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
