#!/usr/bin/env python3
"""Offline verification suite for isolated entryq->shortq controller candidate & queue-variant packages."""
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
CAND_DIR = LANE_DIR / "controller_entryq_reroute_candidate"
SUMMARY_PATH = CAND_DIR / "CANDIDATE_SUMMARY.json"

TEST_QSTAT_USER_WITH_4_STALLED = """\
Job Id: 1429337.mmaster02
    Job_Name = PK_C1_C00_EXP5R1_DONOR_V4
    Job_Owner = pr21vyci@mlogin01
    job_state = Q
    queue = normal_imfdfkmq

Job Id: 1429358.mmaster02
    Job_Name = PK_EXP5R1_PATCH_RESTART_V1_DC
    Job_Owner = pr21vyci@mlogin01
    job_state = Q
    queue = normal_imfdfkmq

Job Id: 1429359.mmaster02
    Job_Name = PK_C2_C00_EXP5R1_DONOR_DC
    Job_Owner = pr21vyci@mlogin01
    job_state = Q
    queue = normal_imfdfkmq

Job Id: 1429361.mmaster02
    Job_Name = PK_C4_EXP5R1_SEVENHOLE_DONOR_DC
    Job_Owner = pr21vyci@mlogin01
    job_state = Q
    queue = normal_imfdfkmq
"""

TEST_QSTAT_QF_ENTRYQ = """\
Queue: entryq
    queue_type = Route
    Priority = 10
    total_jobs = 0
    acl_group_enable = True
    acl_groups = localtestuser,t1-dl-rights-hpc_administratoren,
\tt2-dl-rights-hpc_longtermuser,t2-dl-rights-hpc_supporter,
\tt2-dl-rights-hpc_user
    route_destinations = shortq,mediumq,longq,gpuq,short_nmofatq,short_geofatq,
\tgpulongq
    enabled = True
    started = True
"""

TEST_QSTAT_QF_SHORTQ = """\
Queue: shortq
    queue_type = Execution
    Priority = 75
    total_jobs = 90
    from_route_only = True
    resources_max.ncpus = 2100
    resources_max.walltime = 12:00:00
    default_chunk.Qlist = shortq
    enabled = True
    started = True
"""


def _load_mod(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256_upper(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


class EntryqRerouteCandidateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
        cls.live_gate = _load_mod("live_mode1_gate_eq_test", REPO_ROOT / "scripts/hpc/mode1_execution_gate.py")
        cls.cand_trust = _load_mod("cand_exp_v5_trust_eq_test", CAND_DIR / "exp_v5_g0_patch_trust_root.py")
        # Point mode1_execution_gate's sibling trust-root import at CAND_DIR temporarily
        sys.modules["exp_v5_g0_patch_trust_root"] = cls.cand_trust
        cls.cand_gate = _load_mod("cand_mode1_gate_eq_test", CAND_DIR / "mode1_execution_gate.py")
        cls.cand_gate.g0exp5 = cls.cand_trust
        cls.cand_pref = _load_mod("cand_preflight_eq_test", CAND_DIR / "preflight_package49_authorization.py")

    def test_01_live_controller_untouched_and_hashes_match(self) -> None:
        for fname, info in self.summary["candidate_files"].items():
            live_p = REPO_ROOT / info["live_relpath"]
            cand_p = REPO_ROOT / info["candidate_relpath"]
            self.assertTrue(live_p.is_file(), f"Missing live file {live_p}")
            self.assertTrue(cand_p.is_file(), f"Missing candidate file {cand_p}")
            self.assertEqual(_sha256_upper(live_p), info["live_before_sha256"], f"Live hash drifted: {fname}")
            self.assertEqual(_sha256_upper(cand_p), info["candidate_after_sha256"], f"Candidate hash mismatch: {fname}")
            self.assertNotEqual(info["live_before_sha256"], info["candidate_after_sha256"], f"Unchanged candidate: {fname}")

    def test_02_queue_variant_decks_uel_obstacle_byte_identical(self) -> None:
        pairs = [
            (
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve",
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4_entryq/solve",
                "PK_C1_C00_EXP5R1_DONOR_V3.inp",
            ),
            (
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc",
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1_entryq/dc",
                "PK_EXP5R1_PATCH_RESTART_V1.inp",
            ),
            (
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor/dc",
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor_entryq/dc",
                "PK_C2_C00_EXP5R1_DONOR.inp",
            ),
            (
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole/dc",
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole_entryq/dc",
                "PK_C4_EXP5R1_SEVENHOLE_DONOR.inp",
            ),
            (
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/solve",
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1_entryq/solve",
                "PK_EXP5R1_PATCH_RESTART_V1.inp",
            ),
            (
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor/solve",
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor_entryq/solve",
                "PK_C2_C00_EXP5R1_DONOR.inp",
            ),
            (
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole/solve",
                "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole_entryq/solve",
                "PK_C4_EXP5R1_SEVENHOLE_DONOR.inp",
            ),
        ]
        immutable = [
            "f42_mixed_uel_committed_obstacle_exp_v5_r1.for",
            "job_notifications.sh",
            "n2_execution_guard.py",
            "cb_obstacle_v1.txt",
            "cb_obstacle_v1.sha256",
        ]
        for src_rel, dst_rel, deck in pairs:
            for fn in [deck] + immutable:
                self.assertEqual(
                    _sha256_upper(REPO_ROOT / src_rel / fn),
                    _sha256_upper(REPO_ROOT / dst_rel / fn),
                    f"Byte identity broken for {dst_rel}/{fn}",
                )

    def test_03_live_controller_rejects_all_entryq_manifests(self) -> None:
        for pkg in self.summary["active_entryq_packages"]:
            mpath = REPO_ROOT / pkg["manifest_path"]
            with self.assertRaises(Exception):
                self.live_gate.validate_manifest(mpath)

    def test_04_candidate_validates_active_and_rejects_offline_stage2(self) -> None:
        for pkg in self.summary["active_entryq_packages"]:
            mpath = REPO_ROOT / pkg["manifest_path"]
            batch, key, _ = self.cand_gate.validate_manifest(mpath, root=REPO_ROOT)
            self.assertEqual(key.upper(), pkg["manifest_sha256"])
            self.cand_gate.require_named_job_fresh(batch, root=REPO_ROOT, manifest_key=key)
            res = self.cand_trust.verify_pre_reservation_readonly(mpath, pkg["job_id"], REPO_ROOT)
            self.assertTrue(res["ok"])

        for pkg in self.summary["offline_stage2_solve_packages"]:
            mpath = REPO_ROOT / pkg["manifest_path"]
            with self.assertRaises(Exception):
                self.cand_gate.validate_manifest(mpath, root=REPO_ROOT)

    def test_05_candidate_preserves_legacy_profiles(self) -> None:
        legacy_manifests = [
            "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P0_case1_c00_exp5_r1_donor_v4/solve/M1_P0_C1_C00_EXP5R1_DONOR_V4_MANIFEST.json",
            "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/G0_exp5_r1_restart_parity_v1/dc/M1_PK_EXP5R1_PATCH_RESTART_V1_DC_MANIFEST.json",
            "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P1_case2_c00_exp5_r1_donor/dc/M1_PK_C2_C00_EXP5R1_DONOR_DC_MANIFEST.json",
            "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages/P2_case4_exp5_r1_seven_hole/dc/M1_PK_C4_EXP5R1_SEVENHOLE_DONOR_DC_MANIFEST.json",
        ]
        for rel in legacy_manifests:
            _, key, _ = self.cand_gate.validate_manifest(REPO_ROOT / rel, root=REPO_ROOT)
            self.assertEqual(len(key), 64)

    def _run_mocked_preflight(
        self,
        pkg: dict,
        qstat_user_out: str = TEST_QSTAT_USER_WITH_4_STALLED,
        qstat_entryq_out: str = TEST_QSTAT_QF_ENTRYQ,
        qstat_shortq_out: str = TEST_QSTAT_QF_SHORTQ,
        id_groups: str = "t2-dg-role_student t2-dl-rights-hpc_hw_kieferams t2-dl-rights-hpc_user",
        submission_queue_override: str | None = None,
        mutate_batch_fn=None,
    ):
        mpath = REPO_ROOT / pkg["manifest_path"]
        batch = json.loads(mpath.read_text(encoding="utf-8"))
        if mutate_batch_fn:
            mutate_batch_fn(batch)
        with tempfile.TemporaryDirectory(prefix="entryq_pf_") as td:
            tdp = Path(td)
            home_dir = tdp / "home"
            cfg = home_dir / ".config/adaptive-remeshing/notifications.env"
            cfg.parent.mkdir(parents=True, exist_ok=True)
            cfg.write_text("TELEGRAM_BOT_TOKEN=test\nTELEGRAM_CHAT_ID=123\n", encoding="utf-8")

            run_mirror = tdp / "run_dir"
            run_mirror.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(mpath, run_mirror / mpath.name)
            for fn in batch["files"]:
                shutil.copyfile(mpath.parent / fn, run_mirror / fn)

            dc_mirror = tdp / "dc_dir"
            if pkg.get("stage") == 2:
                rcpt = json.loads((REPO_ROOT / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json").read_text(encoding="utf-8"))
                shutil.copyfile(REPO_ROOT / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json", run_mirror / "g0_stage1_terminal_receipt.json")
                att_dir = dc_mirror / "attempts" / rcpt["attempt_id"]
                att_dir.mkdir(parents=True, exist_ok=True)
                # Build synthetic DAT and guard receipt matching receipt digests? Instead patch hashlib or build exact match!
                dat_bytes = b"EXP_V5_R1 Method C PK_C1_C00_EXP5R1_DONOR_V3\nANALYSIS DATACHECK COMPLETE\n"
                guard_bytes = b'{"ok":true}'
                rcpt["dat_sha256"] = hashlib.sha256(dat_bytes).hexdigest().upper()
                rcpt["dc_guard_receipt_sha256"] = hashlib.sha256(guard_bytes).hexdigest().upper()
                core_keys = (
                    "schema", "contract_id", "manifest_sha256", "reservation_id", "controller_res_id",
                    "pbs_job_id", "job", "attempt_id", "command_sha256", "run_dir", "deck_sha256",
                    "uel_sha256", "exit_status", "datacheck_complete", "remote_attempt_dat_path",
                    "remote_dat_path", "dat_sha256", "exec_record_sha256", "dc_guard_receipt_sha256",
                    "scheduler_terminal_sha256", "notification_evidence_sha256", "stdout_sha256",
                    "submission_receipt_verified", "scheduler_terminal_verified", "notification_verified",
                )
                core = {k: (str(rcpt[k]).upper() if k.endswith("_sha256") else rcpt[k]) for k in core_keys}
                rcpt["receipt_sha256"] = hashlib.sha256(json.dumps(core, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest().upper()
                (run_mirror / "g0_stage1_terminal_receipt.json").write_text(json.dumps(rcpt), encoding="utf-8")
                (att_dir / "PK_C1_C00_EXP5R1_DONOR_V3_DC.dat").write_bytes(dat_bytes)
                (att_dir / "G0_EXP5_DATACHECK_RECEIPT.json").write_bytes(guard_bytes)
                self._last_synth_rcpt = rcpt

            def fake_remote_fs(posix_path: str) -> Path:
                if posix_path == pkg["run_dir"]:
                    return run_mirror
                if "/attempts/" in posix_path and pkg.get("stage") == 2:
                    rel = posix_path.split("/mode1_c1_c00_exp5r1_donor_v3_dc/", 1)[1]
                    return dc_mirror / rel
                return run_mirror / Path(posix_path).name

            def fake_run(cmd, *args, **kwargs):
                class Res:
                    def __init__(self, rc, out):
                        self.returncode = rc
                        self.stdout = out
                        self.stderr = ""

                if cmd[:3] == ["qstat", "-f", "-u"]:
                    return Res(0, qstat_user_out)
                if cmd == ["qstat", "-Qf", "entryq"]:
                    return Res(0, qstat_entryq_out)
                if cmd == ["qstat", "-Qf", "shortq"]:
                    return Res(0, qstat_shortq_out)
                if cmd[:2] == ["qstat", "-Qf"]:
                    return Res(0, qstat_entryq_out)
                if cmd == ["id", "-Gn"]:
                    return Res(0, id_groups)
                if cmd[0] == "bash" and len(cmd) == 2 and cmd[1] == "-n":
                    return Res(0, "")
                return Res(0, "")

            def fake_run_shell(body: str, expected_status: int = 0) -> str:
                import re as _re
                m = _re.search(r'^export CAPTURE=(.+)$', body, flags=_re.MULTILINE)
                if m:
                    cap_p = Path(m.group(1).strip())
                    if "notify_submitted" in body:
                        cap_p.write_text(
                            " - SUBMITTED]\n - STARTED]\n - COMPLETED]\n - COMPLETED]\n - FAILED]\n - TERMINATED]\n",
                            encoding="utf-8",
                        )
                    elif expected_status == 0:
                        cap_p.write_text(" - COMPLETED]\n", encoding="utf-8")
                    elif expected_status == 1:
                        cap_p.write_text(" - FAILED]\n", encoding="utf-8")
                    else:
                        cap_p.write_text(" - TERMINATED]\n", encoding="utf-8")
                return "TELEGRAM_LIVE_CONNECTIVITY_VERIFIED"

            payload = {
                "files": batch["files"],
                "manifest_filename": Path(pkg["manifest_path"]).name,
                "manifest_sha256": pkg["manifest_sha256"].lower(),
                "command_sha256": pkg["command_sha256"],
                "submission_queue": submission_queue_override or "entryq",
                "batch": batch,
            }
            with mock.patch.object(self.cand_pref, "_remote_fs_path", side_effect=fake_remote_fs), \
                 mock.patch.object(self.cand_pref, "_stat_mode", return_value=0o600), \
                 mock.patch.object(self.cand_pref, "run_shell", side_effect=fake_run_shell), \
                 mock.patch.object(self.cand_pref.Path, "home", return_value=home_dir), \
                 mock.patch.object(self.cand_pref.shutil, "which", return_value="/usr/sbin/sendmail"), \
                 mock.patch.object(self.cand_pref.subprocess, "run", side_effect=fake_run), \
                 mock.patch.object(self.cand_pref.subprocess, "call", return_value=0):
                return self.cand_pref.check(payload)

    def test_06_preflight_passes_with_4_stalled_jobs_and_fails_closed_on_violations(self) -> None:
        for pkg in self.summary["active_entryq_packages"]:
            proof = self._run_mocked_preflight(pkg)
            self.assertTrue(proof["passed"])
            self.assertEqual(proof["submission_queue"], "entryq")
            self.assertEqual(proof["active_job_count"], 0)

        p0 = self.summary["active_entryq_packages"][0]
        # Fail if 1429337 transitioned to Running (R) -> effective active_count counts it; wait count=1 still <4,
        # so test with 3 other running jobs + 1429337 running -> effective == 4 -> must REJECT!
        extra_3_running = TEST_QSTAT_USER_WITH_4_STALLED + """
Job Id: 1424916.mmaster02
    job_state = R
    queue = normal_imfdfkmq
Job Id: 1429183.mmaster02
    job_state = R
    queue = normal_imfdfkmq
Job Id: 1429277.mmaster02
    job_state = R
    queue = normal_imfdfkmq
"""
        proof_7_total = self._run_mocked_preflight(p0, qstat_user_out=extra_3_running)
        self.assertTrue(proof_7_total["passed"])
        self.assertEqual(proof_7_total["active_job_count"], 3)

        # Now add a 4th non-stalled active job (total 8 -> both effective==4 and total==8 reject)
        extra_4_running = extra_3_running + "\nJob Id: 1429999.mmaster02\n    job_state = Q\n    queue = shortq\n"
        with self.assertRaises((RuntimeError, ValueError)):
            self._run_mocked_preflight(p0, qstat_user_out=extra_4_running)

        # Now test if 1429337 started Running while 3 others run (total=7, effective=4 -> must REJECT!)
        stalled_now_running = extra_3_running.replace("Job Id: 1429337.mmaster02\n    Job_Name = PK_C1_C00_EXP5R1_DONOR_V4\n    Job_Owner = pr21vyci@mlogin01\n    job_state = Q", "Job Id: 1429337.mmaster02\n    Job_Name = PK_C1_C00_EXP5R1_DONOR_V4\n    Job_Owner = pr21vyci@mlogin01\n    job_state = R")
        with self.assertRaises((RuntimeError, ValueError)):
            self._run_mocked_preflight(p0, qstat_user_out=stalled_now_running)

        # ACL failure on entryq
        with self.assertRaises((RuntimeError, ValueError)):
            self._run_mocked_preflight(p0, id_groups="t2-dg-role_student")

        # shortq walltime limit < 12h failure
        with self.assertRaises((RuntimeError, ValueError)):
            self._run_mocked_preflight(p0, qstat_shortq_out=TEST_QSTAT_QF_SHORTQ.replace("12:00:00", "04:00:00"))

        # Wrong submission queue failure
        with self.assertRaises((RuntimeError, ValueError)):
            self._run_mocked_preflight(p0, submission_queue_override="entry_imfdfkmq")

        # Legacy non-reroute job still strictly counts 4 stalled jobs against active_count < 4
        with self.assertRaises((RuntimeError, ValueError)):
            self._run_mocked_preflight(
                p0,
                submission_queue_override="entry_imfdfkmq",
                mutate_batch_fn=lambda b: b.update({"g0_qualification_contract": "EXP_V5_R1_P0_C1_C00_V4_SOLVE_EXACT_BINDING_V1"}),
            )

    def test_07_shadow_lifecycle_prepare_reserve_verify(self) -> None:
        with tempfile.TemporaryDirectory(prefix="entryq_shadow_") as td:
            sroot = Path(td) / "repo"
            (sroot / "project_coordination").mkdir(parents=True)
            shutil.copyfile(REPO_ROOT / "project_coordination/MODE1_EXECUTION_LEDGER.json", sroot / "project_coordination/MODE1_EXECUTION_LEDGER.json")
            shutil.copyfile(REPO_ROOT / "project_coordination/MODE1_BATCH_SUBMISSIONS.json", sroot / "project_coordination/MODE1_BATCH_SUBMISSIONS.json")
            shutil.copytree(REPO_ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages", sroot / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages")
            shutil.copyfile(REPO_ROOT / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json", sroot / "project_coordination/p0_c1_v3_stage1_terminal_receipt.json")

            import time as _time
            for pkg in self.summary["active_entryq_packages"]:
                mpath = sroot / pkg["manifest_path"]
                _time.sleep(0.02)
                proof = self._run_mocked_preflight(pkg)
                if pkg.get("stage") == 2:
                    lp = sroot / "project_coordination/MODE1_EXECUTION_LEDGER.json"
                    ldata = json.loads(lp.read_text(encoding="utf-8"))
                    ldata["g0_exp5_stage1_dc"]["PK_C1_C00_EXP5R1_DONOR_V3_DC"] = self._last_synth_rcpt
                    lp.write_text(json.dumps(ldata, indent=2), encoding="utf-8")
                batch, key, _ = self.cand_gate.validate_manifest(mpath, root=sroot)
                prep_key = self.cand_gate.prepare(
                    {
                        "manifest_path": str(mpath),
                        "preflight": proof,
                    },
                    root=sroot,
                )
                self.assertEqual(prep_key, key)
                self.cand_gate.reserve(pkg["command"], root=sroot)
                # Duplicate reservation must be denied fail-closed
                with self.assertRaises((RuntimeError, ValueError)):
                    self.cand_gate.reserve(pkg["command"], root=sroot)

    def test_08_ps1_ast_syntax_valid(self) -> None:
        for fname in ("Invoke-Mode1Execution.ps1", "Submit-Mode1Batch.ps1", "Invoke-GuardedSsh.ps1"):
            fpath = CAND_DIR / fname
            ps_cmd = (
                f"$err=$null;[void][System.Management.Automation.Language.Parser]::ParseFile('{fpath}',[ref]$null,[ref]$err);"
                "if($err -and $err.Count -gt 0){$err|ForEach-Object{$_.Message};exit 1}"
            )
            proc = subprocess.run(["powershell", "-NoProfile", "-Command", ps_cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            self.assertEqual(proc.returncode, 0, f"PS1 parse error in {fname}: {proc.stdout} {proc.stderr}")


if __name__ == "__main__":
    unittest.main()
