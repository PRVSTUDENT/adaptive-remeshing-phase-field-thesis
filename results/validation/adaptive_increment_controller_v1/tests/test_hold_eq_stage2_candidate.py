#!/usr/bin/env python3
"""Offline tests for isolated 3-file hold-equilibrated Stage-2 SOLVE candidate (bound to 1429495-1429497)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

REPO_ROOT = Path(__file__).resolve().parents[4]
BASE = REPO_ROOT / "results/validation/adaptive_increment_controller_v1"
CAND_DIR = BASE / "controller_hold_eq_stage2_candidate"


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestHoldEqStage2Candidate(unittest.TestCase):
    def test_01_live_hashes_match_and_ast_clean(self) -> None:
        summary = json.loads((CAND_DIR / "CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
        self.assertFalse(summary["live_controller_modified_beyond_stage1_dc_deploy"])
        for _name, info in summary["candidate_files"].items():
            self.assertEqual(_sha256_upper(REPO_ROOT / info["live_relpath"]), info["live_before_sha256"])
            self.assertEqual(_sha256_upper(REPO_ROOT / info["candidate_relpath"]), info["candidate_after_sha256"])
        ps1 = CAND_DIR / "Invoke-GuardedSsh.ps1"
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{ps1}',[ref]$t,[ref]$e);Write-Output $e.Count"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(r.stdout.strip(), "0")

    def test_02_all3_stage2_solves_validate_against_sealed_dc_receipts(self) -> None:
        summary = json.loads((CAND_DIR / "CANDIDATE_SUMMARY.json").read_text(encoding="utf-8"))
        trust_cand = _load_mod("trust_hold_eq_s2_test", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
        sys.modules["exp_v5_g0_patch_trust_root"] = trust_cand
        gate_cand = _load_mod("gate_hold_eq_s2_test", REPO_ROOT / "scripts/hpc/mode1_execution_gate.py")
        gate_cand.g0exp5 = trust_cand
        pre_cand = _load_mod("pre_hold_eq_s2_test", CAND_DIR / "preflight_package49_authorization.py")

        self.assertEqual(len(summary["stage2_solve_packages"]), 3)
        for sv in summary["stage2_solve_packages"]:
            sv_man = REPO_ROOT / sv["manifest_rel"]
            self.assertEqual(_sha256_upper(sv_man), sv["manifest_sha256"])
            _batch, key, _ = gate_cand.validate_manifest(sv_man, root=REPO_ROOT)
            self.assertEqual(key.upper(), sv["manifest_sha256"])
            res = trust_cand.verify_pre_reservation_readonly(sv_man, sv["job_id"], REPO_ROOT)
            self.assertTrue(res["ok"], f"Pre-reservation check failed for {sv['job_id']}: {res}")
            self.assertIn(sv["contract_id"], pre_cand.G0_EXP5_PREFLIGHT_PROFILES)
            rcpt = json.loads((REPO_ROOT / sv["dc_receipt_path"]).read_text(encoding="utf-8"))
            self.assertEqual(rcpt["pbs_job_id"], sv["dc_pbs_job_id"])
            self.assertEqual(rcpt["exit_status"], 0)
            self.assertTrue(rcpt["datacheck_complete"])


if __name__ == "__main__":
    unittest.main()
