# -*- coding: utf-8 -*-
"""
Targeted regression tests closing CBV2-BLOCK-08..09 and G0-R05..R07:
  - Isolated EXP_V5 G0 adapter (mode1-exp-v5-g0-patch-v1) genuine end-to-end DC ->
    record_g0_stage1_outcome -> SOLVE flow (no manual completion-ledger injection).
  - Real PowerShell Submit-Mode1Batch.ps1 execution against mocked SSH/safety-gate inside an
    isolated shadow repo verifying G0 routing, contract file upload, qsub dispatch, and
    negative rejections (EXP_V5 fall-through, SOLVE without Stage-1 receipt).
  - Adversarial G0-R05 & G0-R07 rejections: forged 2-field dict, wrong PBS job, substituted
    DAT digest, tampered manifest/PBS resources/command, rehashed altered cb_obstacle_v1.txt,
    preflight refusal without g0_stage1_terminal_receipt.json.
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

    def test_g0_genuine_dc_to_solve_terminal_recording_and_ps_routing(self):
        dc_man = G0_DIR / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
        sv_man = G0_DIR / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"
        dc_batch, dc_key, _ = self.gate.validate_manifest(dc_man, REPO_ROOT)
        sv_batch, sv_key, _ = self.gate.validate_manifest(sv_man, REPO_ROOT)

        with tempfile.TemporaryDirectory() as td:
            troot = Path(td)
            hpc_dir, tg0 = _build_shadow_repo(troot)
            tdc_man = tg0 / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
            tsv_man = tg0 / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"

            # Mocked .agents transport & safety gate for functional PowerShell Submit-Mode1Batch test (G0-R06)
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

            # 1. Stage-1 DC: prepare -> reserve -> real Submit-Mode1Batch.ps1 execution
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
            ssh_log_dc = log_file.read_text(encoding="utf-8")
            self.assertIn("cb_obstacle_v1.txt", ssh_log_dc)
            self.assertIn("cb_exec_mode_v3.txt", ssh_log_dc)
            self.assertIn("submit_PK_EXP5_PATCH_EQ_Q1_DC.pbs", ssh_log_dc)

            # 2. Forged 2-field dict in g0_exp5_stage1_dc MUST be rejected BEFORE calling Stage-2 SOLVE (G0-R05 #1)
            dat_p = troot / "PK_EXP5_PATCH_EQ_Q1_DC.dat"
            dat_b = b"header\nANALYSIS DATACHECK COMPLETE\n"
            dat_p.write_bytes(dat_b)
            dat_sha = hashlib.sha256(dat_b).hexdigest().upper()
            bad_sv_proof = _make_mock_proof(self.gate, tsv_man, sv_batch, "PASS", dat_sha=dat_sha, rcpt_sha="A" * 64)
            self.gate.prepare({"manifest_path": str(tsv_man), "preflight": bad_sv_proof}, root=troot)

            forged = self.gate.read_ledger(troot)
            forged.setdefault("g0_exp5_stage1_dc", {})["PK_EXP5_PATCH_EQ_Q1_DC"] = {"exit_status": 0, "datacheck_complete": True}
            self.gate.save_ledger(forged, troot)
            with self.assertRaises(Exception):
                self.gate.reserve(sv_batch["jobs"][0]["command"], root=troot)
            forged.pop("g0_exp5_stage1_dc", None)
            self.gate.save_ledger(forged, troot)

            # 3. Real controller terminal-outcome recording API (NO manual dict insertion!)
            rcpt_out = troot / "g0_stage1_terminal_receipt.json"
            rec = self.gate.record_g0_stage1_outcome(
                tdc_man, pbs_job_id="1499901.mmaster02", exit_status=0,
                dat_path=dat_p, receipt_out_path=rcpt_out, root=troot,
            )
            self.assertEqual(rec["dat_sha256"], dat_sha)
            self.assertTrue(rcpt_out.is_file())

            # Negative G0-R05: mismatched preflight dat_sha256 must fail prepare/reserve
            wrong_sv_proof = _make_mock_proof(
                self.gate, tsv_man, sv_batch, "PASS",
                dat_sha="B" * 64, rcpt_sha=rec["receipt_sha256"],
            )
            self.gate.prepare({"manifest_path": str(tsv_man), "preflight": wrong_sv_proof}, root=troot)
            with self.assertRaises(Exception):
                self.gate.reserve(sv_batch["jobs"][0]["command"], root=troot)

            # Positive Stage-2 SOLVE with authenticated Stage-1 DAT & terminal receipt digest + PS routing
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

            # Negative G0-R06: Submit-Mode1Batch rejects Stage-2 SOLVE if Stage-1 receipt missing
            ps_no_rcpt = self.gate.read_ledger(troot)
            ps_no_rcpt.pop("g0_exp5_stage1_dc", None)
            self.gate.save_ledger(ps_no_rcpt, troot)
            ps_fail = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                 str(hpc_dir / "Submit-Mode1Batch.ps1"), "-ManifestPath", str(tsv_man), "-Job", "PK_EXP5_PATCH_EQ_Q1"],
                stdin=subprocess.DEVNULL, capture_output=True, text=True,
            )
            self.assertNotEqual(ps_fail.returncode, 0)

    def test_g0_r05_to_r07_adversarial_rejections(self):
        with tempfile.TemporaryDirectory() as td:
            troot = Path(td)
            hpc_dir, tg0 = _build_shadow_repo(troot)
            dc_man = tg0 / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
            sv_man = tg0 / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"

            # 1. EXP_V5 smuggled onto generic adapter fails BOTH gate and Submit-Mode1Batch.ps1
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

            # 2. Modified PBS resource request (ncpus=2) with unchanged declared manifest fails validation (G0-R07 #1)
            pbs_sv = tg0 / "solve" / "submit_PK_EXP5_PATCH_EQ_Q1.pbs"
            pbs_orig = pbs_sv.read_bytes()
            pbs_sv.write_text(pbs_orig.decode("utf-8").replace("ncpus=1", "ncpus=2"), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.validate_manifest(sv_man, troot)
            pbs_sv.write_bytes(pbs_orig)

            # 3. Rehashed altered cb_obstacle_v1.txt fails content/digest validation (G0-R07 #3)
            ob_txt_p = tg0 / "dc" / "cb_obstacle_v1.txt"
            ob_sha_p = tg0 / "dc" / "cb_obstacle_v1.sha256"
            ob_orig = ob_txt_p.read_bytes()
            ob_mod = ob_orig.decode("ascii").replace("1 0.5 1", "1 0.0 1").encode("ascii")
            ob_txt_p.write_bytes(ob_mod)
            ob_sha_p.write_text(hashlib.sha256(ob_mod).hexdigest() + "\n", encoding="ascii")
            dc_obj = json.loads(dc_man.read_text(encoding="utf-8"))
            dc_obj["files"]["cb_obstacle_v1.txt"] = hashlib.sha256(ob_mod).hexdigest()
            dc_obj["files"]["cb_obstacle_v1.sha256"] = hashlib.sha256(ob_sha_p.read_bytes()).hexdigest()
            dc_man.write_text(json.dumps(dc_obj), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.validate_manifest(dc_man, troot)

            # 4. Recording Stage-1 outcome without prior reservation or wrong DAT fails closed (G0-R05)
            dat_bad = troot / "incomplete.dat"
            dat_bad.write_bytes(b"NO DATACHECK BANNER\n")
            with self.assertRaises(Exception):
                self.gate.record_g0_stage1_outcome(
                    G0_DIR / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json",
                    pbs_job_id="1499901.mmaster02", exit_status=0, dat_path=dat_bad, root=troot,
                )

            # 5. Stale/missing g0_stage1_terminal_receipt.json rejects blind DAT fallback in preflight script AST/logic (G0-R07)
            pf_txt = (CAND_DIR / "preflight_package49_authorization.py").read_text(encoding="utf-8")
            self.assertNotIn("G0_EXP5_DC_DAT_PATH", pf_txt)
            self.assertIn("g0_stage1_terminal_receipt.json", pf_txt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
