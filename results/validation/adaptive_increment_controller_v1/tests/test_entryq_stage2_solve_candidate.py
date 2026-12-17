#!/usr/bin/env python3
"""Offline verification for Stage-2 SOLVE entryq candidate (P1 Case 2 + P2 Case 4 7-hole, G0 Restart blocked)."""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

THIS_DIR = Path(__file__).resolve().parent
LANE_DIR = THIS_DIR.parent
REPO_ROOT = LANE_DIR.parents[2]
CAND_DIR = LANE_DIR / "controller_entryq_stage2_solve_candidate"
SUMMARY_PATH = CAND_DIR / "CANDIDATE_SUMMARY.json"


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


class EntryqStage2SolveCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
        cls.cand_trust = _load_mod("cand_s2_trust_test", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
        sys.modules["exp_v5_g0_patch_trust_root"] = cls.cand_trust
        cls.cand_gate = _load_mod("cand_s2_gate_test", REPO_ROOT / "scripts/hpc/mode1_execution_gate.py")
        cls.cand_gate.g0exp5 = cls.cand_trust
        cls.cand_pref = _load_mod("cand_s2_pref_test", CAND_DIR / "preflight_package49_authorization.py")

    def test_01_live_hashes_match_and_candidate_validates_passing_stage2_only(self) -> None:
        for fname, info in self.summary["candidate_files"].items():
            self.assertEqual(_sha256_upper(REPO_ROOT / info["live_relpath"]), info["live_before_sha256"])
            self.assertEqual(_sha256_upper(REPO_ROOT / info["candidate_relpath"]), info["candidate_after_sha256"])

        for pkg in self.summary["stage2_solve_packages"]:
            mpath = REPO_ROOT / pkg["manifest_path"]
            batch, key, _ = self.cand_gate.validate_manifest(mpath, root=REPO_ROOT)
            self.assertEqual(key.upper(), pkg["manifest_sha256"])
            res = self.cand_trust.verify_pre_reservation_readonly(mpath, pkg["job"], REPO_ROOT)
            self.assertTrue(res["ok"])

        # Failed G0 Restart Stage-2 SOLVE must remain blocked fail-closed!
        g0_s2 = REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1_entryq/solve/M1_PK_EXP5R1_PATCH_RESTART_V1_EQ_MANIFEST.json"
        with self.assertRaises(Exception):
            self.cand_gate.validate_manifest(g0_s2, root=REPO_ROOT)

    def test_02_shadow_stage2_preflight_and_reserve_bound_to_1429448_and_1429449(self) -> None:
        qstat_qf_entryq = "Queue: entryq\n    queue_type = Route\n    acl_group_enable = True\n    acl_groups = t2-dl-rights-hpc_user\n    route_destinations = shortq,mediumq\n    enabled = True\n    started = True\n"
        qstat_qf_shortq = "Queue: shortq\n    queue_type = Execution\n    from_route_only = True\n    resources_max.walltime = 12:00:00\n    enabled = True\n    started = True\n"

        with tempfile.TemporaryDirectory(prefix="eq_s2_shadow_") as td:
            tdp = Path(td)
            sroot = tdp / "repo"
            (sroot / "project_coordination").mkdir(parents=True)
            shutil.copyfile(REPO_ROOT / "project_coordination/MODE1_EXECUTION_LEDGER.json", sroot / "project_coordination/MODE1_EXECUTION_LEDGER.json")
            shutil.copyfile(REPO_ROOT / "project_coordination/MODE1_BATCH_SUBMISSIONS.json", sroot / "project_coordination/MODE1_BATCH_SUBMISSIONS.json")
            shutil.copytree(REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages", sroot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages")

            home_dir = tdp / "home"
            cfg = home_dir / ".config/adaptive-remeshing/notifications.env"
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_text("TELEGRAM_BOT_TOKEN=t\nTELEGRAM_CHAT_ID=1\n", encoding="utf-8")

            for pkg in self.summary["stage2_solve_packages"]:
                mpath = sroot / pkg["manifest_path"]
                batch = json.loads(mpath.read_text(encoding="utf-8"))
                rcpt_src = REPO_ROOT / pkg["dc_receipt_path"]
                shutil.copyfile(rcpt_src, sroot / pkg["dc_receipt_path"])
                rcpt = json.loads(rcpt_src.read_text(encoding="utf-8"))

                run_mir = tdp / f"run_{pkg['job']}"
                run_mir.mkdir()
                shutil.copyfile(mpath, run_mir / mpath.name)
                shutil.copyfile(rcpt_src, run_mir / "g0_stage1_terminal_receipt.json")
                for fn in batch["files"]:
                    shutil.copyfile(mpath.parent / fn, run_mir / fn)

                dc_mir = tdp / f"dc_{pkg['job']}"
                att_dir = dc_mir / "attempts" / rcpt["attempt_id"]
                att_dir.mkdir(parents=True)
                ev_dir = REPO_ROOT / (pkg["manifest_path"].replace("/solve/" + mpath.name, "/dc/evidence/" + rcpt["pbs_job_id"]))
                shutil.copyfile(ev_dir / f"{rcpt['job']}.dat", att_dir / f"{rcpt['job']}.dat")
                shutil.copyfile(ev_dir / "G0_EXP5_DATACHECK_RECEIPT.json", att_dir / "G0_EXP5_DATACHECK_RECEIPT.json")

                def fake_rfs(pp: str, _rm=run_mir, _dm=dc_mir, _rd=pkg["run_dir"], _dcd=rcpt["run_dir"]):
                    if pp == _rd:
                        return _rm
                    if pp.startswith(_dcd + "/"):
                        return _dm / pp[len(_dcd) + 1 :]
                    return _rm / Path(pp).name

                def fake_run(cmd, *args, **kwargs):
                    class Res:
                        def __init__(self, rc, out):
                            self.returncode, self.stdout, self.stderr = rc, out, ""
                    if cmd[:3] == ["qstat", "-f", "-u"]:
                        return Res(0, "Job Id: 1429446.mmaster02\n    job_state = R\n    queue = shortq\n")
                    if cmd == ["qstat", "-Qf", "entryq"]:
                        return Res(0, qstat_qf_entryq)
                    if cmd == ["qstat", "-Qf", "shortq"]:
                        return Res(0, qstat_qf_shortq)
                    if cmd == ["id", "-Gn"]:
                        return Res(0, "t2-dg-role_student t2-dl-rights-hpc_user")
                    return Res(0, "")

                def fake_shell(body: str, expected_status: int = 0) -> str:
                    import re as _re
                    m = _re.search(r'^export CAPTURE=(.+)$', body, flags=_re.MULTILINE)
                    if m:
                        cp = Path(m.group(1).strip())
                        if "notify_submitted" in body:
                            cp.write_text(" - SUBMITTED]\n - STARTED]\n - COMPLETED]\n - COMPLETED]\n - FAILED]\n - TERMINATED]\n", encoding="utf-8")
                        elif expected_status == 0:
                            cp.write_text(" - COMPLETED]\n", encoding="utf-8")
                        elif expected_status == 1:
                            cp.write_text(" - FAILED]\n", encoding="utf-8")
                        else:
                            cp.write_text(" - TERMINATED]\n", encoding="utf-8")
                    return "TELEGRAM_LIVE_CONNECTIVITY_VERIFIED"

                payload = {
                    "files": batch["files"],
                    "manifest_filename": mpath.name,
                    "manifest_sha256": pkg["manifest_sha256"].lower(),
                    "command_sha256": pkg["command_sha256"],
                    "submission_queue": "entryq",
                    "batch": batch,
                }
                with mock.patch.object(self.cand_pref, "_remote_fs_path", side_effect=fake_rfs), \
                     mock.patch.object(self.cand_pref, "_stat_mode", return_value=0o600), \
                     mock.patch.object(self.cand_pref, "run_shell", side_effect=fake_shell), \
                     mock.patch.object(self.cand_pref.Path, "home", return_value=home_dir), \
                     mock.patch.object(self.cand_pref.shutil, "which", return_value="/usr/sbin/sendmail"), \
                     mock.patch.object(self.cand_pref.subprocess, "run", side_effect=fake_run), \
                     mock.patch.object(self.cand_pref.subprocess, "call", return_value=0):
                    proof = self.cand_pref.check(payload)

                self.assertTrue(proof["passed"])
                self.assertEqual(proof["datachecks"][pkg["job"]]["status"], "PASS")
                key = self.cand_gate.prepare({"manifest_path": str(mpath), "preflight": proof}, root=sroot)
                self.cand_gate.reserve(pkg["command"], root=sroot)
                with self.assertRaises((RuntimeError, ValueError)):
                    self.cand_gate.reserve(pkg["command"], root=sroot)


if __name__ == "__main__":
    unittest.main()
