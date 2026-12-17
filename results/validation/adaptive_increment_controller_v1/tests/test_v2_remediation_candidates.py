#!/usr/bin/env python3
"""Offline tests for isolated V2 remediation packages (C2 V2, C4 V2, G0 Restart V2, C1 V5)."""
from __future__ import annotations

import difflib
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

THIS_DIR = Path(__file__).resolve().parent
LANE_DIR = THIS_DIR.parent
REPO_ROOT = LANE_DIR.parents[2]
PKG_BASE = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
CAND_DIR = LANE_DIR / "controller_v2_remediation_stage1_candidate"
SUMMARY_PATH = CAND_DIR / "CANDIDATE_SUMMARY.json"


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


class V2RemediationCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
        cls.cand_trust = _load_mod("cand_v2_trust_test", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
        sys.modules["exp_v5_g0_patch_trust_root"] = cls.cand_trust
        cls.cand_gate = _load_mod("cand_v2_gate_test", REPO_ROOT / "scripts/hpc/mode1_execution_gate.py")
        cls.cand_gate.g0exp5 = cls.cand_trust
        cls.cand_pref = _load_mod("cand_v2_pref_test", CAND_DIR / "preflight_package49_authorization.py")

    def test_01_live_hashes_unchanged_and_controller_ast_clean(self) -> None:
        for fname, info in self.summary["candidate_files"].items():
            self.assertEqual(_sha256_upper(REPO_ROOT / info["live_relpath"]), info["live_before_sha256"])
            self.assertEqual(_sha256_upper(REPO_ROOT / info["candidate_relpath"]), info["candidate_after_sha256"])

        ps1 = CAND_DIR / "Invoke-GuardedSsh.ps1"
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"$e=$null;$t=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{ps1}',[ref]$t,[ref]$e);Write-Output $e.Count"],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(r.stdout.strip(), "0")

    def test_02_exact_deck_deltas_preserve_physics_and_uel(self) -> None:
        expected_uel_sha = "40D3803C6EC6A7757B567A3A3466EEFDAD4832B59EAB67077128242271FFC120"
        for ch in self.summary["dc_then_solve_chain_plan"]:
            dc = ch["stage1_dc"]
            sv = ch["offline_stage2_solve"]
            dc_dir = (REPO_ROOT / dc["manifest_rel"]).parent
            sv_dir = (REPO_ROOT / sv["manifest_rel"]).parent
            self.assertEqual(_sha256_upper(dc_dir / "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"), expected_uel_sha)
            self.assertEqual(_sha256_upper(sv_dir / "f42_mixed_uel_committed_obstacle_exp_v5_r1.for"), expected_uel_sha)
            self.assertEqual(_sha256_upper(dc_dir / "cb_obstacle_v1.txt"), _sha256_upper(sv_dir / "cb_obstacle_v1.txt"))
            self.assertEqual(_sha256_upper(dc_dir / dc["deck_filename"]), _sha256_upper(sv_dir / sv["deck_filename"]))
            self.assertEqual(dc["deck_sha256_upper"], sv["deck_sha256_upper"])

        # Specific physical remediation assertions:
        c2_v1 = (PKG_BASE / "P1_case2_c00_exp5_r1_donor_entryq/dc/PK_C2_C00_EXP5R1_DONOR.inp").read_text(encoding="utf-8")
        c2_v2 = (PKG_BASE / "P1_case2_c00_exp5_r1_donor_v2_entryq/dc/PK_C2_C00_EXP5R1_DONOR_V2.inp").read_text(encoding="utf-8")
        self.assertIn("*STATIC, RIKS", c2_v1)
        self.assertNotIn("RIKS", c2_v2)
        self.assertIn("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n20, 20, 25, 35, 30, 4, 50, 10", c2_v2)
        self.assertIn("*CONTROLS, PARAMETERS=LINE SEARCH\n4", c2_v2)

        g0_v2 = (PKG_BASE / "G0_exp5_r1_restart_parity_v2_entryq/dc/PK_EXP5R1_PATCH_RESTART_V2.inp").read_text(encoding="utf-8")
        self.assertNotIn("MISESERI", g0_v2)
        self.assertIn("*RESTART, READ, STEP=1, INC=1, END STEP", g0_v2)

        c1_v5 = (PKG_BASE / "P0_case1_c00_exp5_r1_donor_v5_entryq/dc/PK_C1_C00_EXP5R1_DONOR_V5.inp").read_text(encoding="utf-8")
        self.assertIn("N_RP, 2, 2, 0.008850", c1_v5)
        self.assertIn("*CONTROLS, PARAMETERS=TIME INCREMENTATION\n20, 20, 25, 35, 30, 4, 50, 10", c1_v5)
        self.assertIn("0.002, 1.0, 1.0e-11, 0.002", c1_v5)

    def test_03_stage1_dc_contracts_pass_and_stage2_solve_fail_closed(self) -> None:
        qstat_qf_entryq = "Queue: entryq\n    queue_type = Route\n    acl_group_enable = True\n    acl_groups = t2-dl-rights-hpc_user\n    route_destinations = shortq,mediumq\n    enabled = True\n    started = True\n"
        qstat_qf_shortq = "Queue: shortq\n    queue_type = Execution\n    from_route_only = True\n    resources_max.walltime = 12:00:00\n    enabled = True\n    started = True\n"

        with tempfile.TemporaryDirectory(prefix="v2_dc_shadow_") as td:
            tdp = Path(td)
            sroot = tdp / "repo"
            (sroot / "project_coordination").mkdir(parents=True)
            shutil.copyfile(REPO_ROOT / "project_coordination/MODE1_EXECUTION_LEDGER.json", sroot / "project_coordination/MODE1_EXECUTION_LEDGER.json")
            shutil.copyfile(REPO_ROOT / "project_coordination/MODE1_BATCH_SUBMISSIONS.json", sroot / "project_coordination/MODE1_BATCH_SUBMISSIONS.json")

            home_dir = tdp / "home"
            cfg = home_dir / ".config/adaptive-remeshing/notifications.env"
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_text("TELEGRAM_BOT_TOKEN=t\nTELEGRAM_CHAT_ID=1\n", encoding="utf-8")

            for ch in self.summary["dc_then_solve_chain_plan"]:
                dc = ch["stage1_dc"]
                sv = ch["offline_stage2_solve"]

                # Offline Stage-2 SOLVE must remain blocked in Stage-1 controller candidate
                sv_mpath = REPO_ROOT / sv["manifest_rel"]
                with self.assertRaises(Exception):
                    self.cand_gate.validate_manifest(sv_mpath, root=REPO_ROOT)

                # Stage-1 DC validates + passes preflight in shadow mirror
                dc_mpath_orig = REPO_ROOT / dc["manifest_rel"]
                rel_pkg_dir = dc_mpath_orig.parent.relative_to(REPO_ROOT)
                shutil.copytree(dc_mpath_orig.parent, sroot / rel_pkg_dir)
                dc_mpath = sroot / dc["manifest_rel"]
                batch, key, _ = self.cand_gate.validate_manifest(dc_mpath, root=sroot)
                self.assertEqual(key.upper(), dc["manifest_sha256"])

                res = self.cand_trust.verify_pre_reservation_readonly(dc_mpath, dc["job_id"], sroot)
                self.assertTrue(res["ok"])

                run_mir = tdp / f"run_{dc['job_id']}"
                run_mir.mkdir()
                shutil.copyfile(dc_mpath, run_mir / dc_mpath.name)
                for fn in batch["files"]:
                    shutil.copyfile(dc_mpath.parent / fn, run_mir / fn)

                def fake_run(cmd, *args, **kwargs):
                    class Res:
                        def __init__(self, rc, out):
                            self.returncode, self.stdout, self.stderr = rc, out, ""
                    if cmd[:3] == ["qstat", "-f", "-u"]:
                        return Res(0, "")
                    if cmd == ["qstat", "-Qf", "entryq"]:
                        return Res(0, qstat_qf_entryq)
                    if cmd == ["qstat", "-Qf", "shortq"]:
                        return Res(0, qstat_qf_shortq)
                    if cmd == ["id", "-Gn"]:
                        return Res(0, "t2-dg-role_student t2-dl-rights-hpc_user")
                    return Res(0, "")

                def fake_shell(body: str, expected_status: int = 0) -> str:
                    m = re.search(r'^export CAPTURE=(.+)$', body, flags=re.MULTILINE)
                    if m:
                        cp = Path(m.group(1).strip())
                        if "notify_submitted" in body:
                            cp.write_text(
                                " - SUBMITTED]\n - STARTED]\n - COMPLETED]\n - COMPLETED]\n - FAILED]\n - TERMINATED]\n",
                                encoding="utf-8",
                            )
                        elif expected_status == 0:
                            cp.write_text(" - COMPLETED]\n", encoding="utf-8")
                        elif expected_status == 1:
                            cp.write_text(" - FAILED]\n", encoding="utf-8")
                        else:
                            cp.write_text(" - TERMINATED]\n", encoding="utf-8")
                    return "TELEGRAM_LIVE_CONNECTIVITY_VERIFIED"

                payload = {
                    "files": batch["files"],
                    "manifest_filename": dc_mpath.name,
                    "manifest_sha256": key,
                    "command_sha256": batch["jobs"][0]["command_sha256"],
                    "submission_queue": "entryq",
                    "batch": batch,
                }
                with mock.patch.object(self.cand_pref, "_remote_fs_path", side_effect=lambda pp, _rm=run_mir, _rd=dc["run_dir"]: _rm if pp == _rd else _rm / Path(pp).name), \
                     mock.patch.object(self.cand_pref, "_stat_mode", return_value=0o600), \
                     mock.patch.object(self.cand_pref.Path, "home", return_value=home_dir), \
                     mock.patch.object(self.cand_pref.shutil, "which", return_value="/usr/sbin/sendmail"), \
                     mock.patch.object(self.cand_pref.subprocess, "run", side_effect=fake_run), \
                     mock.patch.object(self.cand_pref.subprocess, "call", return_value=0), \
                     mock.patch.object(self.cand_pref, "run_shell", side_effect=fake_shell):
                    proof = self.cand_pref.check(payload)
                self.assertTrue(proof["passed"])
                self.assertEqual(proof["submission_queue"], "entryq")
                self.cand_gate.prepare({"manifest_path": str(dc_mpath), "preflight": proof}, root=sroot)
                self.cand_gate.reserve(dc["command"], root=sroot)
                with self.assertRaises((RuntimeError, ValueError)):
                    self.cand_gate.reserve(dc["command"], root=sroot)


if __name__ == "__main__":
    unittest.main()
