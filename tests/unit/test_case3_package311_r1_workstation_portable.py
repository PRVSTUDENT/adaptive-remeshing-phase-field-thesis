# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package311_r1_workstation_portable.py
============================================================
Covers all 15 Muse required regression cases for Package 311 R1 portable
university workstation workflow (`imfd024`, Stage N1 only, zero Abaqus launches).
"""

import csv
import datetime
import hashlib
import importlib.util
import json
import os
import py_compile
import shutil
import sys
import tarfile
import tempfile
import unittest
import zipfile

import numpy as np

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG311_DIR = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "311_method_c_case3_university_workstation_portable"
)
PKG311_R1_DIR = os.path.join(
    REPO_ROOT, "models", "pandey_kumar_mode1", "311_r1_method_c_case3_university_workstation_portable"
)
ZIP_R1_PATH = os.path.join(
    os.path.expanduser("~"), "Downloads", "Method_C_Case3_Stage_N1_University_PC_P311_R1.zip"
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


def _fmt_i(v):
    s = str(v)
    return "I%2d%s" % (len(s), s)


def _fmt_d(v):
    s = "%22.15E" % float(v)
    return "D" + s.replace("E", "D")


def _build_fixture_attempt(td, d_val=0.80, include_all_gps=True, omit_fil_inc2=False, drop_u4=False):
    att = os.path.join(td, "attempt_n1")
    os.makedirs(att, exist_ok=True)
    job = "PK_C3_STAGE_N1_C0_CONSTR"
    # Minimal 5-node (4 quad corners + RP), 1 Q4 element deck preserving exact Case 3 set names
    inp_p = os.path.join(att, job + ".inp")
    with open(inp_p, "w", encoding="utf-8", newline="\n") as f:
        f.write(
            "*HEADING\nTEST CASE3 MINIMAL FIXTURE\n"
            "*NODE, NSET=ALLNODES\n"
            "1, 0.0, 0.0\n2, 1.0, 0.0\n3, 1.0, 1.0\n4, 0.0, 1.0\n999999, 0.5, 1.0\n"
            "*ELEMENT, TYPE=U11, ELSET=COMB_QUAD\n"
            "1, 1, 2, 3, 4\n"
            "*NSET, NSET=N_LOWER_HOLE\n1, 2\n"
            "*NSET, NSET=N_UPPER_HOLE\n3, 4\n"
            "*NSET, NSET=N_RP\n999999\n"
            "*END STEP\n"
        )
    # 2 accepted increments: (1,1) at u2=0.05 and (2,1) at u2=0.0575
    sta_p = os.path.join(att, job + ".sta")
    with open(sta_p, "w", encoding="utf-8", newline="\n") as f:
        f.write(
            "SUMMARY OF JOB INFORMATION:\n"
            " STEP  INC ATT SEVERE EQUIL TOTAL    TOTAL      STEP       INC OF       DOF    IF\n"
            "   1     1   1     0     1     1  1.000      1.000      1.0000     \n"
            "   2     1   1     0     2     2  1.010      0.010      0.0100     \n"
            " THE ANALYSIS HAS COMPLETED SUCCESSFULLY\n"
        )
    msg_p = os.path.join(att, job + ".msg")
    with open(msg_p, "w", encoding="utf-8", newline="\n") as f:
        f.write("For use by TU Bergakademie Freiberg\nNUMBER OF EQUATIONS 12\n    EQUILIBRIUM ITERATION 1\n")
    dat_p = os.path.join(att, job + ".dat")
    with open(dat_p, "w", encoding="utf-8", newline="\n") as f:
        f.write("TOTAL NUMBER OF VARIABLES IN THE MODEL 12\nTOTAL CPU TIME (SEC) = 0.25\nWALLCLOCK TIME (SEC) = 0.50\n")
    with open(os.path.join(att, job + ".odb"), "w", encoding="utf-8") as f:
        f.write("MOCK_ODB\n")

    # Energy & U5 CSV using exact frozen Pkg 304 headers
    with open(os.path.join(att, "uel_energy_balance.csv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("Step,Increment,TotalTime,StepTime,E_elastic_kNmm,E_fracture_kNmm,E_total_kNmm\n")
        f.write("   1,     1,  0.10000000E+01,  0.10000000E+01,  0.10000000E-02,  0.10000000E-03,  0.11000000E-02\n")
        f.write("   2,     1,  0.10100000E+01,  0.10000000E-01,  0.12000000E-02,  0.30000000E-03,  0.15000000E-02\n")
    with open(os.path.join(att, "uel_u5_state_audit.csv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("Step,Increment,TotalTime,ActiveLower,ActiveUpper,FreeCount,EqBoundCount,MinD,MaxD,MinSlackL,MinSlackU,MaxPhiAbs,MaxAssembledRdAbs,MinLam,MaxLam,MaxHistTrial,MaxHistCommitted,MinDeltaDCommitted,AttemptCount,RollbackCount\n")
        f.write("   1,     1,  0.10000000E+01, 0, 0, 4, 0, 0.0, 0.2, 0.0, 0.8, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1, 0\n")
        f.write("   2,     1,  0.10100000E+01, 0, 0, 4, 0, 0.0, %.8E, 0.0, 0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1, 0\n" % d_val)

    # Zero-strain zero-displacement equilibrium at small zero-stress or exact zero field check
    # Build valid ASCII .fil with exact record keys 2000, 101 (U1,U2,U3,U4), 104 (RF1,RF2)
    def _rec_inc(step, inc, t_tot, t_st, u2_top, d_cur):
        s = "*" + _fmt_i(13) + _fmt_i(2000) + _fmt_d(t_tot) + _fmt_d(t_st) + _fmt_d(0.0) + _fmt_d(0.0) + _fmt_i(1) + _fmt_i(step) + _fmt_i(inc) + _fmt_i(0) + _fmt_d(1.0) + _fmt_d(0.0) + _fmt_d(t_st)
        for nid in (1, 2, 3, 4, 999999):
            uy = u2_top if nid in (3, 4, 999999) else 0.0
            dc = d_cur if nid == 3 else 0.0
            if drop_u4 and nid == 3:
                s += "*" + _fmt_i(5) + _fmt_i(101) + _fmt_i(nid) + _fmt_d(0.0) + _fmt_d(uy)
            else:
                s += "*" + _fmt_i(7) + _fmt_i(101) + _fmt_i(nid) + _fmt_d(0.0) + _fmt_d(uy) + _fmt_d(dc) + _fmt_d(0.0)
        for nid in (1, 2, 3, 4, 999999):
            s += "*" + _fmt_i(5) + _fmt_i(104) + _fmt_i(nid) + _fmt_d(0.0) + _fmt_d(0.0)
        return s

    fil_raw = _rec_inc(1, 1, 1.0, 1.0, 0.05, 0.0)
    if not omit_fil_inc2:
        fil_raw += _rec_inc(2, 1, 1.01, 0.01, 0.0575, d_val)
    with open(os.path.join(att, job + ".fil"), "w", encoding="ascii") as ff:
        ff.write("\n".join(fil_raw[i:i + 80] for i in range(0, len(fil_raw), 80)) + "\n")

    # LOP2_COMMIT snapshot CSV matching exact non-zero tensile GP strain-energy density
    c11 = 210.0 * (1.0 - 0.30) / ((1.0 + 0.30) * (1.0 - 2.0 * 0.30))
    gp_h_vals = {}
    with open(os.path.join(att, "uel_rollback_snapshots.csv"), "w", encoding="utf-8", newline="\n") as sf:
        sf.write("Event,Step,Increment,Attempt,Rollback,Kind,Idx1,Idx2,Val1,Val2,Val3,Val4,Val5,Val6\n")
        for st, inc, u2t, dc in ((1, 1, 0.05, 0.0), (2, 1, 0.0575, d_val)):
            for nid in (1, 2, 3, 4):
                dv = dc if nid == 3 else 0.0
                sf.write("LOP2_COMMIT,%d,%d,1,0,NODE,%d,%d,0.0,%.16E,0.0,1.0,0.0,0.0\n" % (st, inc, nid, nid, dv))
            gp_range = (1, 2, 3, 4) if (include_all_gps or st == 1) else (1, 2)
            # For unit square [0,1]^2 with u=(0, u2t*y): e22=u2t, e11=e12=0 => psi_plus = 0.5 * c11 * u2t^2
            psi_p = 0.5 * c11 * (u2t ** 2)
            for gp in gp_range:
                gp_h_vals[gp] = max(gp_h_vals.get(gp, 0.0), psi_p)
                sf.write("LOP2_COMMIT,%d,%d,1,0,GP,1,%d,0.0,%.16E,0.0,0.0,0.0,0.0\n" % (st, inc, gp, gp_h_vals[gp]))
    return att, job


class TestCase3Package311R1WorkstationPortable(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ep = _load("p311r1_t_ep", os.path.join(PKG311_R1_DIR, "src", "execution_provenance.py"))
        cls.ec = _load("p311r1_t_ec", os.path.join(PKG311_R1_DIR, "src", "execution_controller.py"))
        cls.sw = _load("p311r1_t_sw", os.path.join(PKG311_R1_DIR, "src", "solver_watchdog.py"))
        cls.se = _load("p311r1_t_se", os.path.join(PKG311_R1_DIR, "src", "state_extraction.py"))
        cls.sa = _load("p311r1_t_sa", os.path.join(PKG311_R1_DIR, "src", "scientific_audit.py"))

    def test_01_preserves_pkg311_uel_and_zip_integrity(self):
        self.assertTrue(os.path.isdir(PKG311_DIR))
        self.assertEqual(_sha256(os.path.join(PKG311_R1_DIR, "uel", "f42_mixed_uel_v3_r2.for")), self.ep.EXPECTED_UEL_SHA256)
        self.assertTrue(os.path.isfile(ZIP_R1_PATH))
        with zipfile.ZipFile(ZIP_R1_PATH, "r") as zf:
            names = [i.filename for i in zf.infolist()]
            self.assertNotIn("configuration/authorized_execution.json", names)
            self.assertNotIn("configuration/approved_muse_review.json", names)
            for info in zf.infolist():
                if info.filename.endswith(".sh"):
                    self.assertEqual((info.external_attr >> 16) & 0o777, 0o755)
        with tempfile.TemporaryDirectory() as td:
            with zipfile.ZipFile(ZIP_R1_PATH, "r") as zf:
                zf.extractall(td)
            chk = self.ep.verify_package_integrity(td)
            self.assertTrue(chk["verified"], msg=str(chk["reasons"]))
            # Tamper payload -> rejected
            with open(os.path.join(td, "ONE_COMMAND.txt"), "a", encoding="utf-8") as fh:
                fh.write("# TAMPERED\n")
            chk_bad = self.ep.verify_package_integrity(td)
            self.assertFalse(chk_bad["verified"])

    def test_02_authentic_frozen_k1_formats_parsed_cleanly(self):
        sn, _ = self.sa._load_frozen_stage_n()
        v3r2 = sn.sl.v3r2
        k1_dir = os.path.join(REPO_ROOT, "results", "validation", "evidence_stage_k_package304", "k1_cutback_rollback")
        sta = v3r2.parse_authoritative_sta_rows(os.path.join(k1_dir, "PK_C3_STAGE_K1_CUTBACK_ROLLBACK_sta.txt"))
        eng = v3r2.parse_energy_csv_strict(os.path.join(k1_dir, "PK_C3_STAGE_K1_CUTBACK_ROLLBACK_uel_energy_balance.csv"))
        u5 = v3r2.parse_u5_state_audit_csv(os.path.join(k1_dir, "PK_C3_STAGE_K1_CUTBACK_ROLLBACK_uel_u5_state_audit.csv"))
        self.assertGreaterEqual(len(sta["rows"]), 10)
        self.assertEqual(len(eng), len(sta["rows"]))
        self.assertEqual(len(u5), len(sta["rows"]))

    def test_03_scientific_audit_consumes_frozen_fil_keys_and_writes_complete_npz(self):
        with tempfile.TemporaryDirectory() as td:
            att, job = _build_fixture_attempt(td, d_val=0.80, include_all_gps=True)
            out = os.path.join(td, "out")
            res = self.sa.audit_completed_stage_n1(PKG311_R1_DIR, att, job_prefix=job, out_dir=out)
            snap_v = res["fil_and_committed_snapshot_verification_P311_AUDIT_04"]
            self.assertTrue(snap_v["committed_history_verified"], msg=str(snap_v["snapshot_issues"]))
            npz_p = res["provenance"]["terminal_donor_state_npz"]
            self.assertTrue(os.path.isfile(npz_p))
            with np.load(npz_p) as z:
                for key in ("all_nids", "phase_nids", "u_term", "d_term", "lam_term", "lb_term", "gp_eids", "gp_kpts", "h_term", "terminal_step", "terminal_increment", "terminal_u2_mm", "terminal_rf2_kN"):
                    self.assertIn(key, z.files)
                self.assertEqual(len(z["gp_eids"]), 4)
                self.assertEqual(int(z["terminal_step"]), 2)
                self.assertEqual(int(z["terminal_increment"]), 1)

    def test_04_audit_rejects_missing_fil_inc_missing_u4_and_incomplete_gp_snapshots(self):
        with tempfile.TemporaryDirectory() as td:
            att1, job = _build_fixture_attempt(os.path.join(td, "c1"), omit_fil_inc2=True)
            with self.assertRaises(RuntimeError):
                self.sa.audit_completed_stage_n1(PKG311_R1_DIR, att1, job_prefix=job, out_dir=os.path.join(td, "o1"))

            att2, job = _build_fixture_attempt(os.path.join(td, "c2"), drop_u4=True)
            with self.assertRaises(RuntimeError):
                self.sa.audit_completed_stage_n1(PKG311_R1_DIR, att2, job_prefix=job, out_dir=os.path.join(td, "o2"))

            att3, job = _build_fixture_attempt(os.path.join(td, "c3"), include_all_gps=False)
            res3 = self.sa.audit_completed_stage_n1(PKG311_R1_DIR, att3, job_prefix=job, out_dir=os.path.join(td, "o3"))
            self.assertFalse(res3["fil_and_committed_snapshot_verification_P311_AUDIT_04"]["committed_history_verified"])
            self.assertFalse(res3["n1_donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS"]["n2_authorized_exact_raw"])

    def test_05_license_authorization_and_duplicate_copy_rejection_gates(self):
        # P311-LICENSE-01 fail-closed
        self.assertFalse(self.ep.probe_workstation_license_readonly("/nonexistent", _test_probe_runner=lambda _: (1, "err"))["preflight_readonly_pass"])
        self.assertFalse(self.ep.probe_workstation_license_readonly("/app/bin/abq2025", _test_probe_runner=lambda _: (0, "Supplied by Team-SolidSQUAD FlexNet"))["preflight_readonly_pass"])
        self.assertTrue(self.ep.probe_workstation_license_readonly("/app/bin/abq2025", _test_probe_runner=lambda _: (0, "Flexnet server lic.tu-freiberg.de"))["preflight_readonly_pass"])

        # P311-LICENSE-02 & P311-AUTH-01 direct helper refusal
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises(RuntimeError):
                self.ec.execute_datacheck(PKG311_R1_DIR, scratch_root=td, state_dir=td)

            # Build expired / withheld-review / valid bound auth fixtures
            p = self.ep.resolve_pkg_paths(PKG311_R1_DIR)
            lim = self.ep._read_json(p["execution_limits"])
            cfg = self.ep._read_json(p["workstation_cfg"])
            rev_p = os.path.join(td, "rev.json")
            auth_p = os.path.join(td, "auth.json")
            with open(rev_p, "w", encoding="utf-8") as fh:
                json.dump({
                    "handoff_id": "HND-TEST-REV-001", "correlation_id": "HND-TEST-REV-001",
                    "decision": "APPROVE", "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
                    "bounded_workstation_n1_authorization": {"live_execution_authorized": False},
                }, fh)
            now = datetime.datetime.now(datetime.timezone.utc)
            auth_obj = {
                "master_goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
                "package_id": cfg["package_id"], "workstation_hostname": "imfd024", "workstation_username": "pr21vyci",
                "abaqus_executable": "/app/bin/abq2025", "n1_dc_job_name": lim["n1_dc_job_name"],
                "n1_solve_job_name": lim["n1_solve_job_name"], "cpus": 1, "abaqus_memory": "8 gb",
                "max_datachecks": 1, "max_solves": 1, "automatic_retry": False, "stop_before_n2": True,
                "live_execution_authorized": True, "authorized_by_user_confirmation": True,
                "authorized_by_muse_handoff_id": "HND-TEST-REV-001", "validated_review_sha256": _sha256(rev_p),
                "valid_from_utc": (now - datetime.timedelta(hours=1)).isoformat(),
                "valid_until_utc": (now + datetime.timedelta(hours=24)).isoformat(),
                "n1_dc_reservation_id": "RES-DC-20261208-01", "n1_solve_reservation_id": "RES-SOLVE-20261208-01",
                "required_hashes": {
                    "package_manifest_sha256": _sha256(p["manifest_json"]),
                    "inp_sha256": _sha256(p["inp_path"]), "uel_sha256": _sha256(p["uel_path"]),
                    "execution_limits_sha256": _sha256(p["execution_limits"]), "acceptance_criteria_sha256": _sha256(p["acceptance_criteria"]),
                },
            }
            with open(auth_p, "w", encoding="utf-8") as fh:
                json.dump(auth_obj, fh)
            self.assertFalse(self.ep.verify_authorized_execution(PKG311_R1_DIR, auth_file=auth_p, review_file=rev_p)["authorized"])

            # Flip review approval True -> valid; then expire window -> rejected!
            with open(rev_p, "w", encoding="utf-8") as fh:
                json.dump({
                    "handoff_id": "HND-TEST-REV-001", "correlation_id": "HND-TEST-REV-001",
                    "decision": "APPROVE", "goal_id": "METHOD_C_NORMAL_BASELINE_RESOLUTION_V1",
                    "bounded_workstation_n1_authorization": {"live_execution_authorized": True},
                }, fh)
            auth_obj["validated_review_sha256"] = _sha256(rev_p)
            with open(auth_p, "w", encoding="utf-8") as fh:
                json.dump(auth_obj, fh)
            self.assertTrue(self.ep.verify_authorized_execution(PKG311_R1_DIR, auth_file=auth_p, review_file=rev_p)["authorized"])

            auth_obj["valid_until_utc"] = (now - datetime.timedelta(minutes=5)).isoformat()
            with open(auth_p, "w", encoding="utf-8") as fh:
                json.dump(auth_obj, fh)
            self.assertFalse(self.ep.verify_authorized_execution(PKG311_R1_DIR, auth_file=auth_p, review_file=rev_p)["authorized"])

            # P311-PREFLIGHT-03 duplicate copy budget block via shared workstation state dir
            ldg = os.path.join(td, "workstation_once_only_ledger.json")
            self.ep.prepare_immutable_attempt_dir(os.path.join(td, "copyA_att"), ldg, "dcA", "N1_DC", "RES-DC-A", {})
            with self.assertRaises(RuntimeError):
                self.ep.prepare_immutable_attempt_dir(os.path.join(td, "copyB_att"), ldg, "dcB", "N1_DC", "RES-DC-B", {})

    def test_06_sync_controls_partial_failure_preservation_and_permanent_raw_backup(self):
        sync_txt = open(os.path.join(PKG311_R1_DIR, "sync_results.sh"), "r", encoding="utf-8").read()
        self.assertIn("600", sync_txt)
        self.assertIn("--transfers 2", sync_txt)
        self.assertIn("--checkers 4", sync_txt)
        self.assertIn("--bwlimit 5M", sync_txt)
        self.assertIn("--min-age 1m", sync_txt)
        self.assertIn("flock", sync_txt)
        self.assertIn("SYNC_STATUS=FAILED_RC", sync_txt)
        self.assertNotIn("*.inp", sync_txt)

        # Partial failure preservation + permanent raw backup (P311-FAILURE-01 & P311-BACKUP-01)
        with tempfile.TemporaryDirectory() as td:
            att = os.path.join(td, "attempts", "n1_fail")
            os.makedirs(att)
            job = "PK_C3_STAGE_N1_C0_CONSTR"
            with open(os.path.join(att, job + ".odb"), "wb") as f:
                f.write(b"RAW_ODB_BINARY_BYTES")
            with open(os.path.join(att, job + ".dat"), "w", encoding="utf-8") as f:
                f.write("PARTIAL DAT\n")
            out_dir = os.path.join(td, "results")
            os.makedirs(out_dir)
            m = self.se.collect_n1_raw_outputs(att, job, launch_epoch=0.0, out_manifest_path=os.path.join(out_dir, "man.json"), allow_partial=True)
            self.assertTrue(m["partial_collection"])
            diag = self.sa.audit_completed_stage_n1(PKG311_R1_DIR, att, job_prefix=job, out_dir=out_dir, allow_partial_diagnostic=True)
            self.assertFalse(diag["n1_donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS"]["n1_coupled_pass"])
            self.assertTrue(os.path.isfile(os.path.join(out_dir, "N1_DIAGNOSTIC_REPORT.md")))

            arch_root = os.path.join(td, "permanent_archive")
            bak = self.se.backup_raw_attempts_to_permanent_archive(PKG311_R1_DIR, [att], archive_root=arch_root)
            self.assertTrue(bak["all_hashes_verified"])
            self.assertTrue(os.path.isfile(os.path.join(arch_root, "n1_fail", job + ".odb")))
            self.assertTrue(os.path.isfile(os.path.join(arch_root, "RAW_BACKUP_SHA256_MANIFEST.json")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
