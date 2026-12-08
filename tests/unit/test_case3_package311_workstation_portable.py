# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package311_workstation_portable.py
=========================================================
Comprehensive regression & offline verification suite for Package 311 portable
university workstation workflow (`imfd024`, Stage N1 only, zero Abaqus launches).
"""

import csv
import hashlib
import importlib.util
import json
import os
import py_compile
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
import zipfile

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG311_DIR = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "311_method_c_case3_university_workstation_portable"
)
ZIP_PATH = os.path.join(
    os.path.expanduser("~"), "Downloads", "Method_C_Case3_Stage_N1_University_PC_P311.zip"
)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _load(name, path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


class TestCase3Package311WorkstationPortable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ep = _load("p311_t_ep", os.path.join(PKG311_DIR, "src", "execution_provenance.py"))
        cls.ec = _load("p311_t_ec", os.path.join(PKG311_DIR, "src", "execution_controller.py"))
        cls.sw = _load("p311_t_sw", os.path.join(PKG311_DIR, "src", "solver_watchdog.py"))
        cls.se = _load("p311_t_se", os.path.join(PKG311_DIR, "src", "state_extraction.py"))
        cls.sa = _load("p311_t_sa", os.path.join(PKG311_DIR, "src", "scientific_audit.py"))

    def test_01_protected_uel_and_frozen_baselines_preserved(self):
        uel_304 = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2", "f42_mixed_uel_v3_r2.for")
        self.assertEqual(_sha256(uel_304), "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E")
        uel_311 = os.path.join(PKG311_DIR, "uel", "f42_mixed_uel_v3_r2.for")
        self.assertEqual(_sha256(uel_311), "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E")
        c0_ref = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3", "PK_METHOD_C_CASE3_COARSE_JOB1.inp")
        self.assertEqual(_sha256(c0_ref), "1B3C9A62A9644E1E9FD6E8F4AD4B2DC734D69688D80E2655B0A11F8A7A7BDDC2")

    def test_02_all_python_files_compile_and_posix_scripts_lf_no_secrets(self):
        for r, _dirs, files in os.walk(PKG311_DIR):
            if "__pycache__" in r:
                continue
            for fn in files:
                fp = os.path.join(r, fn)
                if fn.endswith(".py"):
                    py_compile.compile(fp, doraise=True)
                if fn.endswith((".sh", ".inp", ".for")):
                    raw = open(fp, "rb").read()
                    self.assertNotIn(b"\r\n", raw, msg="CRLF found in %s" % fp)
                if fn.endswith(".sh"):
                    txt = open(fp, "r", encoding="utf-8").read()
                    self.assertNotIn("crontab", txt)
                    self.assertNotIn("sudo ", txt)
                    self.assertNotIn("sync_method_c.sh", txt)
                    self.assertNotIn("method_c_all_benchmarks_pc", txt)

    def test_03_zip_archive_integrity_unix_modes_and_extracted_smoke(self):
        self.assertTrue(os.path.isfile(ZIP_PATH), msg="Missing ZIP at %s" % ZIP_PATH)
        with zipfile.ZipFile(ZIP_PATH, "r") as zf:
            infos = zf.infolist()
            names = [i.filename for i in infos]
            self.assertIn("run_stage_n1.sh", names)
            self.assertIn("configuration/authorization_candidate.json", names)
            self.assertNotIn("configuration/authorized_execution.json", names)
            for info in infos:
                if info.filename.endswith(".sh"):
                    perm = (info.external_attr >> 16) & 0o777
                    self.assertEqual(perm, 0o755, msg="Script %s mode %o != 755" % (info.filename, perm))

        with tempfile.TemporaryDirectory() as td:
            with zipfile.ZipFile(ZIP_PATH, "r") as zf:
                zf.extractall(td)
            chk = self.ep.verify_package_integrity(td, expected_uel_sha256=self.ep.EXPECTED_UEL_SHA256)
            self.assertTrue(chk["verified"], msg=str(chk["reasons"]))
            sem = self.ep.verify_semantic_deck_equivalence(td)
            self.assertTrue(sem["semantic_equivalence_pass"], msg=str(sem["reasons"]))

    def test_04_authorization_fail_closed_rejects_candidate_and_bad_bindings(self):
        self.assertFalse(self.ep.verify_authorized_execution(PKG311_DIR)["authorized"])
        with tempfile.TemporaryDirectory() as td:
            bad_auth = os.path.join(td, "auth.json")
            base = {
                "live_execution_authorized": True,
                "authorized_by_user_confirmation": True,
                "authorized_by_muse_handoff_id": "HND-MUSE-TEST-001",
                "n1_dc_reservation_id": "FALLBACK_DC_01",
                "n1_solve_reservation_id": "RES-SOLVE-01",
                "automatic_retry": False,
                "required_hashes": {},
            }
            with open(bad_auth, "w", encoding="utf-8") as fh:
                json.dump(base, fh)
            r1 = self.ep.verify_authorized_execution(PKG311_DIR, auth_file=bad_auth)
            self.assertFalse(r1["authorized"])

            # Distinct real IDs but wrong manifest hash -> still rejected
            base["n1_dc_reservation_id"] = "RES-DC-20261208-01"
            base["required_hashes"] = {
                "package_manifest_sha256": "0" * 64,
                "inp_sha256": "0" * 64,
                "uel_sha256": "0" * 64,
                "execution_limits_sha256": "0" * 64,
                "acceptance_criteria_sha256": "0" * 64,
            }
            with open(bad_auth, "w", encoding="utf-8") as fh:
                json.dump(base, fh)
            r2 = self.ep.verify_authorized_execution(PKG311_DIR, auth_file=bad_auth)
            self.assertFalse(r2["authorized"])

    def test_05_p310_preflight_01_02_datacheck_and_ledger_gates(self):
        with tempfile.TemporaryDirectory() as td:
            att = os.path.join(td, "attempts", "dc_1")
            ldg = os.path.join(td, "ledger.json")
            self.ep.prepare_immutable_attempt_dir(att, ldg, "dc_1", "N1_DC", "RES-DC-001", {"job": "DC"})
            inp_c = os.path.join(att, "PK_C3_STAGE_N1_C0_CONSTR.inp")
            uel_c = os.path.join(att, "f42_mixed_uel_v3_r2.for")
            p = self.ep.resolve_pkg_paths(PKG311_DIR)
            with open(inp_c, "wb") as f1, open(p["inp_path"], "rb") as src1:
                f1.write(src1.read())
            with open(uel_c, "wb") as f2, open(p["uel_path"], "rb") as src2:
                f2.write(src2.read())

            dat_p = os.path.join(att, "PK_C3_STAGE_N1_C0_CONSTR_DC.dat")
            msg_p = os.path.join(att, "PK_C3_STAGE_N1_C0_CONSTR_DC.msg")
            out_p = os.path.join(att, "PK_C3_STAGE_N1_C0_CONSTR_DC_stdout.log")
            rec_p = os.path.join(att, "PK_C3_STAGE_N1_C0_CONSTR_DC_exec_record.json")
            rcpt_p = os.path.join(td, "dc_receipt.json")

            t0 = os.path.getmtime(inp_c) - 10.0
            with open(dat_p, "w", encoding="utf-8") as fh:
                fh.write("ANALYSIS DATACHECK COMPLETE WITH 0 FATAL ERRORS\n")
            with open(msg_p, "w", encoding="utf-8") as fh:
                fh.write("For use by TU Bergakademie Freiberg\n")
            with open(out_p, "w", encoding="utf-8") as fh:
                fh.write("Abaqus JOB PK_C3_STAGE_N1_C0_CONSTR_DC COMPLETED\n")
            er_obj = {
                "attempt_id": "dc_1",
                "reservation_id": "RES-DC-001",
                "attempt_dir": att,
                "returncode": 0,
                "launch_epoch": t0,
                "exit_epoch": t0 + 100.0,
                "solver_process_exited": True,
                "descendants_verified_dead": True,
                "timed_out_reason": None,
                "stdout_sha256": _sha256(out_p),
            }
            with open(rec_p, "w", encoding="utf-8") as fh:
                json.dump(er_obj, fh)

            man_sha = _sha256(p["manifest_json"])
            auth_sha = "A" * 64
            dc_v = self.ep.verify_datacheck_strict(
                "dc_1", "RES-DC-001", att, "PK_C3_STAGE_N1_C0_CONSTR_DC",
                dat_p, msg_p, out_p, inp_c, uel_c, man_sha, auth_sha, rec_p,
                expected_uel_sha256=_sha256(uel_c), expected_inp_sha256=_sha256(inp_c),
            )
            self.assertTrue(dc_v["passed"], msg=str(dc_v["reasons"]))
            with open(rcpt_p, "w", encoding="utf-8") as fh:
                json.dump(dc_v, fh)

            # P310-PREFLIGHT-01: Must fail when ledger is still RESERVED_FRESH (not COMPLETED)!
            solve_att = os.path.join(td, "attempts", "solve_1")
            os.makedirs(solve_att)
            s_inp = os.path.join(solve_att, "PK_C3_STAGE_N1_C0_CONSTR.inp")
            s_uel = os.path.join(solve_att, "f42_mixed_uel_v3_r2.for")
            with open(s_inp, "wb") as f1, open(inp_c, "rb") as src1:
                f1.write(src1.read())
            with open(s_uel, "wb") as f2, open(uel_c, "rb") as src2:
                f2.write(src2.read())

            pre_block = self.ep.verify_datacheck_receipt_for_solve(
                rcpt_p, PKG311_DIR, ldg, "PK_C3_STAGE_N1_C0_CONSTR_DC", "RES-DC-001", auth_sha, s_inp, s_uel
            )
            self.assertFalse(pre_block["authorized"])

            # Update ledger to COMPLETED -> must now pass!
            self.ep.update_ledger_lifecycle(ldg, "N1_DC", "dc_1", "RES-DC-001", "COMPLETED", {"authorization_sha256": auth_sha})
            pre_ok = self.ep.verify_datacheck_receipt_for_solve(
                rcpt_p, PKG311_DIR, ldg, "PK_C3_STAGE_N1_C0_CONSTR_DC", "RES-DC-001", auth_sha, s_inp, s_uel
            )
            self.assertTrue(pre_ok["authorized"], msg=str(pre_ok["reasons"]))

            # Tamper original DAT -> must fail fail-closed reopening check!
            with open(dat_p, "a", encoding="utf-8") as fh:
                fh.write("***ERROR TAMPERED\n")
            pre_tamper = self.ep.verify_datacheck_receipt_for_solve(
                rcpt_p, PKG311_DIR, ldg, "PK_C3_STAGE_N1_C0_CONSTR_DC", "RES-DC-001", auth_sha, s_inp, s_uel
            )
            self.assertFalse(pre_tamper["authorized"])

    def test_06_watchdog_datacheck_finite_wall_timeout_kills_process(self):
        with tempfile.TemporaryDirectory() as td:
            log_p = os.path.join(td, "wd_dc.log")
            rec_p = os.path.join(td, "wd_dc_rec.json")
            res = self.sw.run_monitored_command(
                cmd=[sys.executable, "-c", "import time; print('START', flush=True); time.sleep(10)"],
                work_dir=td,
                stdout_log_path=log_p,
                sta_path=None,
                inactivity_limit_s=999.0,
                total_wall_limit_s=0.4,
                poll_interval_s=0.05,
                enforce_accepted_increment_watchdog=False,
                exec_record_out=rec_p,
                attempt_id="dc_wd",
                reservation_id="RES-DC-WD",
                step_key="N1_DC",
            )
            self.assertIsNotNone(res["timed_out_reason"])
            self.assertIn("TOTAL_WALL_LIMIT_EXCEEDED", res["timed_out_reason"])
            self.assertTrue(res["process_tree_terminated"])
            self.assertTrue(res["solver_process_exited"])

    def test_07_license_n0_checks_reject_solidsquad_and_localhost_9999(self):
        with tempfile.TemporaryDirectory() as td:
            msg_bad = os.path.join(td, "bad.msg")
            out_bad = os.path.join(td, "bad.out")
            with open(msg_bad, "w", encoding="utf-8") as fh:
                fh.write("For use by Supplied by Team-SolidSQUAD\n")
            with open(out_bad, "w", encoding="utf-8") as fh:
                fh.write("Checked out 1 token from Flexnet server localhost (out of 9999).\n")
            r = self.ep.verify_license_attribution_corroboration(msg_bad, out_bad)
            self.assertFalse(r["corroborating_attribution_pass"])
            self.assertGreaterEqual(len(r["reasons"]), 2)

    def test_08_raw_output_collection_and_synthetic_scientific_audit_with_plots(self):
        with tempfile.TemporaryDirectory() as td:
            att = os.path.join(td, "attempt_solve")
            out = os.path.join(td, "results_out")
            os.makedirs(att)
            os.makedirs(out)
            job = "PK_C3_STAGE_N1_C0_CONSTR"
            p = self.ep.resolve_pkg_paths(PKG311_DIR)
            with open(os.path.join(att, job + ".inp"), "wb") as f1, open(p["inp_path"], "rb") as s1:
                f1.write(s1.read())

            for ext in (".msg", ".dat", ".fil", ".odb"):
                with open(os.path.join(att, job + ext), "w", encoding="utf-8") as fh:
                    if ext == ".msg":
                        fh.write("For use by TU Bergakademie Freiberg\nNUMBER OF EQUATIONS 14438\n")
                    elif ext == ".dat":
                        fh.write("TOTAL NUMBER OF VARIABLES IN THE MODEL 14438\nTOTAL CPU TIME (SEC) = 1.2\nWALLCLOCK TIME (SEC) = 1.5\n")
                    else:
                        fh.write("PLACEHOLDER\n")
            with open(os.path.join(att, job + ".sta"), "w", encoding="utf-8") as fh:
                fh.write("  1  1  1  0  1  1  0.5  0.5  0.5\n THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n")
            with open(os.path.join(att, "uel_energy_balance.csv"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write("step,inc,e_elas_tot,e_frac_tot\n1,1,0.01,0.001\n")
            with open(os.path.join(att, "uel_u5_state_audit.csv"), "w", encoding="utf-8", newline="\n") as fh:
                fh.write("step,inc,nid,d,lam,lb,ub\n")

            man_p = os.path.join(out, "raw_manifest.json")
            col = self.se.collect_n1_raw_outputs(att, job, launch_epoch=0.0, out_manifest_path=man_p)
            self.assertTrue(col["ready_for_frozen_n1_audit"], msg=str(col["reasons"]))
            self.assertEqual(col["classification_scope"], "ARTIFACT_AVAILABILITY_AND_HASH_INTEGRITY_ONLY_NOT_SCIENTIFIC_PASS")

            # Run scientific audit with zero accepted FIL frames -> cleanly holds N1/N2 & writes diagnostic!
            res = self.sa.audit_completed_stage_n1(PKG311_DIR, att, job_prefix=job, out_dir=out)
            self.assertFalse(res["n1_donor_eligibility_N1_ENDPOINT_01_RAW_BOUNDS_01"]["n1_coupled_pass"])
            self.assertTrue(os.path.isfile(os.path.join(out, "N1_INDEPENDENT_REVIEW_HANDOFF.json")))
            self.assertTrue(os.path.isfile(os.path.join(out, "N1_DIAGNOSTIC_REPORT.md")))

            # Test specimen figure generator directly with synthetic chronological trajectory
            sn, _ = self.sa._load_frozen_stage_n()
            mesh = sn.sl.parse_case3_mesh_and_sets_from_inp(p["inp_path"])
            term_d = {nid: 0.0 for nid in mesh["nodes"]}
            term_d[10] = 0.85
            synth_rows = [
                {"step": 1, "inc": 1, "u2_rp_mm": 0.0, "rf2_rp_kN": 0.0, "w_ext_signed_kNmm": 0.0, "e_elas_kNmm": 0.0, "e_frac_kNmm": 0.0, "raw_max_d": 0.0},
                {"step": 1, "inc": 2, "u2_rp_mm": 0.05, "rf2_rp_kN": 4.0, "w_ext_signed_kNmm": 0.10, "e_elas_kNmm": 0.09, "e_frac_kNmm": 0.01, "raw_max_d": 0.55},
                {"step": 2, "inc": 1, "u2_rp_mm": 0.0575, "rf2_rp_kN": 3.8, "w_ext_signed_kNmm": 0.129, "e_elas_kNmm": 0.08, "e_frac_kNmm": 0.049, "raw_max_d": 0.85},
            ]
            synth_aud = [
                {"stationarity_inf_kNmm": 1e-11, "max_free_mech_residual_kN": 1e-12},
                {"stationarity_inf_kNmm": 2e-11, "max_free_mech_residual_kN": 2e-12},
            ]
            figs = self.sa._generate_specimen_figures(
                out, mesh["nodes"], mesh["quads"], mesh["tris"], synth_rows, synth_aud, term_d, None, job
            )
            self.assertEqual(len(figs), 3)
            for meta in figs.values():
                self.assertTrue(os.path.isfile(meta["path"]))
                self.assertGreater(os.path.getsize(meta["path"]), 5000)

            # Test review tar.gz excludes .odb/.fil while preserving lightweight artifacts
            pkg_fake = os.path.join(td, "fake_pkg")
            os.makedirs(os.path.join(pkg_fake, "results"))
            with open(os.path.join(pkg_fake, "results", "N1_INDEPENDENT_REVIEW_HANDOFF.json"), "w", encoding="utf-8") as fh:
                fh.write("{}\n")
            arch_p = os.path.join(out, "review.tar.gz")
            arch_res = self.se.build_review_archive(pkg_fake, att, job, arch_p)
            self.assertGreater(arch_res["files_included"], 2)
            with tarfile.open(arch_p, "r:gz") as tf:
                members = tf.getnames()
                self.assertFalse(any(m.endswith((".odb", ".fil", ".res")) for m in members))


if __name__ == "__main__":
    unittest.main(verbosity=2)
