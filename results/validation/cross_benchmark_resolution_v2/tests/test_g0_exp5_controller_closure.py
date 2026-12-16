# -*- coding: utf-8 -*-
"""
Targeted regression tests closing CBV2-BLOCK-08 & CBV2-BLOCK-09:
  - Isolated EXP_V5 G0 adapter (mode1-exp-v5-g0-patch-v1) positive DC + SOLVE flow.
  - Negative rejections: unauthorized UEL substitution (CE8D5EDC / EXP_V4), EXP_V5
    smuggled onto generic mode1-qualified-batch-v2, shared DC/SOLVE cb_exec_mode_v3,
    Stage-2 SOLVE before Stage-1 DC completion, and duplicate reservations.
  - Preserves B45K V6 and RC03 V4 R3 manifest validation + PS1 AST zero errors.
"""
import copy
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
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
    spec = importlib.util.spec_from_file_location("cand_pf", str(CAND_DIR / "preflight_package49_authorization.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_mock_proof(gate_mod, mpath: Path, batch: dict, status: str, dat_sha: str | None = None):
    files = {name: hashlib.sha256((mpath.parent / name).read_bytes()).hexdigest() for name in batch["files"]}
    key = hashlib.sha256(mpath.read_bytes()).hexdigest()
    job = batch["jobs"][0]
    dc_entry = {"status": status, "job_kind": job["job_kind"], "input_sha256": files[job["input"]], "dat_sha256": dat_sha}
    return {
        "passed": True,
        "pbs_email_verified": True,
        "telegram_verified": True,
        "candidate_manifest_sha256": key,
        "file_hashes": files,
        "batch_spec_sha256": gate_mod.digest(json.dumps(batch, sort_keys=True, separators=(",", ":")).encode()),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "active_job_count": 1,
        "datachecks": {job["id"]: dc_entry},
    }


class TestG0Exp5ControllerClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gate = _load_candidate_gate()
        cls.preflight = _load_candidate_preflight()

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

        # Preserve B45K V6 & RC03 V4 R3 manifest validations under candidate gate
        b45k_man = REPO_ROOT / "models/pandey_kumar_mode1/327_c3_b45k_riks_prep/C3_B45K_RIKS_SOLVE_AUTHORIZATION_V6.json"
        rc03_man = REPO_ROOT / "models/pandey_kumar_mode1/333_rc03v4_stage1_hold_dc_v2/STAGE1_HOLD_DATACHECK_CONTROLLER_LAUNCH_MANIFEST_V5.json"
        self.gate.validate_manifest(b45k_man, REPO_ROOT)
        self.gate.validate_manifest(rc03_man, REPO_ROOT)

    def test_g0_dc_and_solve_flow_plus_negative_rejections(self):
        dc_man = G0_DIR / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
        sv_man = G0_DIR / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"

        dc_batch, dc_key, dc_files = self.gate.validate_manifest(dc_man, REPO_ROOT)
        sv_batch, sv_key, sv_files = self.gate.validate_manifest(sv_man, REPO_ROOT)

        with tempfile.TemporaryDirectory() as td:
            troot = Path(td)
            (troot / "project_coordination").mkdir(parents=True, exist_ok=True)
            tg0 = troot / "models" / "pandey_kumar_mode1" / "335_crossbench_exp_v5_packages" / "G0_exp5_hanging_patch_q1"
            shutil.copytree(G0_DIR, tg0)
            tdc_man = tg0 / "dc" / "M1_EXP5_PATCH_EQ_Q1_DC_MANIFEST.json"
            tsv_man = tg0 / "solve" / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"

            # Prepare and reserve Stage-1 DC
            dc_proof = _make_mock_proof(self.gate, tdc_man, dc_batch, "BOOTSTRAP_READY")
            k1 = self.gate.prepare({"manifest_path": str(tdc_man), "preflight": dc_proof}, root=troot)
            self.assertEqual(k1, dc_key)
            r1 = self.gate.reserve(dc_batch["jobs"][0]["command"], root=troot)
            self.assertTrue(str(r1).startswith("RES-M1C3-N2-"))

            # Stage-2 SOLVE must FAIL dependency_error before Stage-1 DC Exit 0 receipt exists
            fake_dat_sha = hashlib.sha256(b"ANALYSIS DATACHECK COMPLETE").hexdigest()
            sv_proof = _make_mock_proof(self.gate, tsv_man, sv_batch, "PASS", dat_sha=fake_dat_sha)
            self.gate.prepare({"manifest_path": str(tsv_man), "preflight": sv_proof}, root=troot)
            with self.assertRaises(Exception):
                self.gate.reserve(sv_batch["jobs"][0]["command"], root=troot)

            # Duplicate DC reservation attempt must ALSO fail closed
            with self.assertRaises(Exception):
                self.gate.reserve(dc_batch["jobs"][0]["command"], root=troot)

            # Record Stage-1 DC completed Exit 0 in ledger -> now Stage-2 SOLVE passes reserve once!
            data = self.gate.read_ledger(troot)
            data.setdefault("g0_exp5_stage1_dc", {})["PK_EXP5_PATCH_EQ_Q1_DC"] = {
                "exit_status": 0, "datacheck_complete": True,
            }
            self.gate.save_ledger(data, troot)
            r2 = self.gate.reserve(sv_batch["jobs"][0]["command"], root=troot)
            self.assertTrue(str(r2).startswith("RES-M1C3-N2-"))

        # Negative regressions inside isolated mode1_execution_gate copy of G0 manifest
        with tempfile.TemporaryDirectory() as mtmp:
            mt_root = Path(mtmp) / "models" / "pandey_kumar_mode1" / "g0_neg"
            shutil.copytree(G0_DIR / "solve", mt_root)
            mp = mt_root / "M1_EXP5_PATCH_EQ_Q1_MANIFEST.json"

            # 1. Smuggling EXP_V5 on generic production adapter mode1-qualified-batch-v2 -> REJECT
            bad1 = json.loads(mp.read_text(encoding="utf-8"))
            bad1["adapter"] = "mode1-qualified-batch-v2"
            bad1["technical_stage"] = "C1-2"
            mp.write_text(json.dumps(bad1), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.validate_manifest(mp, Path(mtmp))

            # 2. Substituting CE8D5EDC into EXP_V5 G0 adapter -> REJECT
            shutil.rmtree(mt_root)
            shutil.copytree(G0_DIR / "solve", mt_root)
            (mt_root / "f42_mixed_uel_committed_obstacle_exp_v5.for").write_bytes(b"fake CE8D5EDC")
            bad2 = json.loads(mp.read_text(encoding="utf-8"))
            bad2["files"]["f42_mixed_uel_committed_obstacle_exp_v5.for"] = hashlib.sha256(b"fake CE8D5EDC").hexdigest()
            mp.write_text(json.dumps(bad2), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.validate_manifest(mp, Path(mtmp))

            # 3. Copying DC's cb_exec_mode_v3 into SOLVE (BLOCK-09 violation) -> REJECT
            shutil.rmtree(mt_root)
            shutil.copytree(G0_DIR / "solve", mt_root)
            for fn in ("cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256"):
                shutil.copy2(G0_DIR / "dc" / fn, mt_root / fn)
            bad3 = json.loads(mp.read_text(encoding="utf-8"))
            for fn in ("cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256"):
                bad3["files"][fn] = hashlib.sha256((mt_root / fn).read_bytes()).hexdigest()
            mp.write_text(json.dumps(bad3), encoding="utf-8")
            with self.assertRaises(Exception):
                self.gate.validate_manifest(mp, Path(mtmp))


if __name__ == "__main__":
    unittest.main(verbosity=2)
