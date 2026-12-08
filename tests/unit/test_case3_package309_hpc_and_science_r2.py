# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package309_hpc_and_science_r2.py
======================================================
Comprehensive positive & negative test suite for Package 309 hardened HPC workflow
and corrected Investigations A/B/C & R2 figures (0 Abaqus runs, 0 HPC SSH/PBS).
"""

from __future__ import division, print_function

import hashlib
import importlib.util
import json
import math
import os
import shutil
import sys
import time

import numpy as np
import pytest

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG309_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "309_method_c_case3_stage_n_hpc_hardened")
PKG290_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3")
READINESS_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n_pkg309_hpc_hardened_readiness.json")
SCIENCE_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_pkg309_corrected_science_audits.json")
EXPECTED_UEL_SHA = "DF936C9F7D970902A3BA70CCE0888C22F382644DA9C3B15C4162D951DA47E64E"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for blk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(blk)
    return h.hexdigest().upper()


def _write_complete_donor_npz(npz_p, d_term_arr, h_term_arr=None, u2_val=0.0575):
    if h_term_arr is None:
        h_term_arr = np.full(18297, 0.005, dtype=np.float64)
    u_arr = np.zeros((4813, 2), dtype=np.float64)
    u_arr[-1, 1] = u2_val
    np.savez(
        npz_p,
        all_nids=np.arange(1, 4814, dtype=np.int64),
        phase_nids=np.arange(1, 4813, dtype=np.int64),
        u_term=u_arr,
        d_term=np.asarray(d_term_arr, dtype=np.float64),
        lam_term=np.zeros(4812, dtype=np.float64),
        lb_term=np.zeros(4812, dtype=np.float64),
        gp_eids=np.arange(1, 18298, dtype=np.int64),
        gp_kpts=np.ones(18297, dtype=np.int64),
        h_term=np.asarray(h_term_arr, dtype=np.float64),
        terminal_u2_mm=np.array(u2_val, dtype=np.float64),
        terminal_rf2_kN=np.array(3.85, dtype=np.float64),
    )


def _make_valid_donor_fixture(tmp_path, pipe, pkg_copy):
    """Create a complete valid N1 donor + N2 transfer + N1/N2 receipt offline fixture."""
    n1_inp = os.path.join(str(pkg_copy), "PK_C3_STAGE_N1_C0_CONSTR.inp")
    n2_inp = os.path.join(str(tmp_path), "PK_C3_STAGE_N2_C1_CONSTR.inp")
    shutil.copyfile(n1_inp, n2_inp)
    uel_p = os.path.join(str(pkg_copy), "f42_mixed_uel_v3_r2.for")
    prov = pipe.verify_package_provenance(str(pkg_copy), expected_uel_sha256=EXPECTED_UEL_SHA, inp_path=n1_inp)
    assert prov["verified"] is True

    att_dir = os.path.join(str(tmp_path), "att_n1_solve_001")
    os.makedirs(att_dir, exist_ok=True)
    t0 = time.time() - 5.0
    job = "PK_C3_STAGE_N1_C0_CONSTR"

    sta_p = os.path.join(att_dir, job + ".sta")
    with open(sta_p, "w", encoding="utf-8") as fh:
        fh.write(" SUMMARY OF JOB INFORMATION:\n")
        fh.write("   1   1   1   0  1  1  1.000   1.000   1.000\n")
        fh.write("   2   1  1U   0  2  2  1.050   0.050   0.050\n")
        fh.write("   2   1   2   0  3  3  1.150   0.150   0.150\n")

    for fn, content in (
        ("uel_energy_balance.csv", "step,increment,E_el,E_fr\n1,1,0.10,0.01\n2,1,0.09,0.04\n"),
        ("uel_u5_state_audit.csv", "step,increment,min_d,max_d\n1,1,0.0,0.45\n2,1,0.0,0.92\n"),
        ("uel_commit_rollback_audit.csv", "step,increment,accepted\n1,1,1\n2,1,1\n"),
    ):
        with open(os.path.join(att_dir, fn), "w", encoding="utf-8") as fh:
            fh.write(content)

    # Copy authentic cluster datacheck artifacts using copyfile so mtime >= launch_epoch
    dat_n1 = os.path.join(att_dir, "PK_C3_STAGE_N1_C0_CONSTR_DC.dat")
    msg_n1 = os.path.join(att_dir, "PK_C3_STAGE_N1_C0_CONSTR_DC.msg")
    out_n1 = os.path.join(att_dir, "PK_C3_STAGE_N1_C0_CONSTR_DC_wrapper_stdout.txt")
    shutil.copyfile(os.path.join(PKG290_DIR, "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4_DC.dat"), dat_n1)
    shutil.copyfile(os.path.join(PKG290_DIR, "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4_DC.msg"), msg_n1)
    with open(out_n1, "w", encoding="utf-8") as fh:
        fh.write("Abaqus JOB PK_C3_STAGE_N1_C0_CONSTR_DC\nAbaqus JOB PK_C3_STAGE_N1_C0_CONSTR_DC COMPLETED\n")

    n1_rcpt_p = os.path.join(str(tmp_path), "N1_DATACHECK_RECEIPT.json")
    r_dc1 = pipe.verify_hpc_datacheck_strict_v2(
        attempt_id="att_n1_dc_001", dc_job="PK_C3_STAGE_N1_C0_CONSTR_DC", dc_rc=0,
        dc_dat_path=dat_n1, dc_msg_path=msg_n1, dc_stdout_path=out_n1,
        inp_path=n1_inp, uel_path=uel_p, manifest_sha256=prov["manifest_sha256"],
        launch_epoch=t0, solver_process_exited=True, expected_uel_sha256=EXPECTED_UEL_SHA,
    )
    assert r_dc1["passed"] is True, r_dc1["reasons"]
    with open(n1_rcpt_p, "w", encoding="utf-8") as fh:
        json.dump(r_dc1, fh, indent=2)

    n2_rcpt_p = os.path.join(str(tmp_path), "N2_DATACHECK_RECEIPT.json")
    out_n2 = os.path.join(att_dir, "PK_C3_STAGE_N2_C1_CONSTR_DC_wrapper_stdout.txt")
    with open(out_n2, "w", encoding="utf-8") as fh:
        fh.write("Abaqus JOB PK_C3_STAGE_N2_C1_CONSTR_DC\nAbaqus JOB PK_C3_STAGE_N2_C1_CONSTR_DC COMPLETED\n")
    r_dc2 = pipe.verify_hpc_datacheck_strict_v2(
        attempt_id="att_n2_dc_001", dc_job="PK_C3_STAGE_N2_C1_CONSTR_DC", dc_rc=0,
        dc_dat_path=dat_n1, dc_msg_path=msg_n1, dc_stdout_path=out_n2,
        inp_path=n2_inp, uel_path=uel_p, manifest_sha256=prov["manifest_sha256"],
        launch_epoch=t0, solver_process_exited=True, expected_uel_sha256=EXPECTED_UEL_SHA,
    )
    assert r_dc2["passed"] is True, r_dc2["reasons"]
    with open(n2_rcpt_p, "w", encoding="utf-8") as fh:
        json.dump(r_dc2, fh, indent=2)

    npz_p = os.path.join(str(tmp_path), "n1_donor_state.npz")
    d_arr = np.zeros(4812, dtype=np.float64)
    d_arr[0] = 0.92
    _write_complete_donor_npz(npz_p, d_arr, u2_val=0.0575)
    npz_sha = _sha256(npz_p)

    n1_json_p = os.path.join(str(tmp_path), "N1_AUDIT_SUMMARY.json")
    n1_data = {
        "donor_source_class": "STAGE_N1_CONSTRAINED_AUTHENTIC",
        "donor_eligibility_N1_ENDPOINT_AND_RAW_BOUNDS": {
            "n1_endpoint_pass": True,
            "n1_coupled_pass": True,
            "exact_raw_0_1_admissible": True,
            "n2_authorized_exact_raw": True,
        },
        "terminal_summary": {
            "pass": True,
            "u2_rp_mm": 0.0575,
            "raw_min_d": 0.0,
            "raw_max_d": 0.92,
            "step2_inc_count": 48,
            "max_step2_inc_limit": 250,
            "max_inc_exhausted": False,
        },
        "provenance": {
            "terminal_donor_state_npz": npz_p,
            "terminal_donor_state_sha256": npz_sha,
            "n1_inp_sha256": _sha256(n1_inp),
        },
    }
    with open(n1_json_p, "w", encoding="utf-8") as fh:
        json.dump(n1_data, fh, indent=2)

    tm_p = os.path.join(str(tmp_path), "N2_TRANSFER_MANIFEST_VERIFIED.json")
    tm = {
        "donor_provenance": {"step": 2, "increment": 48, "state_sha256": npz_sha, "actual_u2_mm": 0.0575, "actual_rf2_kN": 3.85},
        "causal_f1852_indicator": {"uses_future_frames": False, "historical_K2_donor_allowed": False},
        "receiver_mesh_audit_M3": {"mesh_changed": True, "min_detj": 0.0041},
        "receiver_lb_exact_0_1": True,
        "common_point_sampled_audit_L0_COMMONPOINT_01_03": {"sampled_irreversibility_pass": True, "total_unmatched_points": 0, "overall_min_diff_all_sets": 0.0},
        "n2_transfer_gate_pass": True,
        "n2_inp_sha256": _sha256(n2_inp),
    }
    with open(tm_p, "w", encoding="utf-8") as fh:
        json.dump(tm, fh, indent=2)

    return {
        "t0": t0, "att_dir": att_dir, "job": job, "sta_p": sta_p,
        "dat_n1": dat_n1, "msg_n1": msg_n1, "out_n1": out_n1,
        "n1_inp": n1_inp, "n2_inp": n2_inp, "uel_p": uel_p,
        "prov": prov, "n1_rcpt_p": n1_rcpt_p, "n2_rcpt_p": n2_rcpt_p,
        "npz_p": npz_p, "n1_json_p": n1_json_p, "tm_p": tm_p,
    }


def test_pkg309_provenance_frozen_199a50dec_and_notify_unresolved():
    b308 = _load("p309_b308", os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n_hpc_package308.py"))
    b309 = _load("p309_b309", os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n_hpc_package309.py"))
    pipe = _load("p309_pipe", os.path.join(PKG309_DIR, "stage_n_hpc_pipeline.py"))

    assert b308.verify_frozen_pkg307_untouched()["all_match"] is True
    for rel, exp in b309.FROZEN_PKG308_EXPECTED_SHA.items():
        assert _sha256(os.path.join(REPO_ROOT, rel.replace("/", os.sep))) == exp

    prov = pipe.verify_package_provenance(
        PKG309_DIR,
        inp_path=os.path.join(PKG309_DIR, "PK_C3_STAGE_N1_C0_CONSTR.inp"),
        expected_uel_sha256=EXPECTED_UEL_SHA,
    )
    assert prov["verified"] is True, prov["reasons"]

    rd = json.load(open(READINESS_JSON, "r", encoding="utf-8"))
    assert rd["telegram_notification_contract"] == "UNRESOLVED"
    assert rd["execution_counts"]["cumulative_pbs_submissions_preserved"] == 113
    assert rd["execution_counts"]["local_abaqus_runs"] == 0
    assert rd["execution_counts"]["hpc_pbs_submissions"] == 0
    assert rd["execution_counts"]["hpc_ssh_connections"] == 0


def test_pkg309_datacheck_positive_cluster_and_negative_gates(tmp_path):
    pipe = _load("p309_pipe2", os.path.join(PKG309_DIR, "stage_n_hpc_pipeline.py"))
    pkg_copy = tmp_path / "pkg309"
    shutil.copytree(PKG309_DIR, str(pkg_copy))
    fix = _make_valid_donor_fixture(tmp_path, pipe, pkg_copy)

    # Positive check using both authentic cluster JOB4 and JOB5 .dat/.msg files
    for job_dc in ("PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4_DC", "PK_METHOD_C_CASE3_CYCLE4_REFINED_JOB5_DC"):
        dat_f = tmp_path / (job_dc + ".dat")
        msg_f = tmp_path / (job_dc + ".msg")
        shutil.copyfile(os.path.join(PKG290_DIR, job_dc + ".dat"), str(dat_f))
        shutil.copyfile(os.path.join(PKG290_DIR, job_dc + ".msg"), str(msg_f))
        out_f = tmp_path / (job_dc + "_out.txt")
        out_f.write_text("Abaqus JOB PK_C3_STAGE_N1_C0_CONSTR_DC COMPLETED\n", encoding="utf-8")
        res = pipe.verify_hpc_datacheck_strict_v2(
            attempt_id="pos_" + job_dc, dc_job="PK_C3_STAGE_N1_C0_CONSTR_DC", dc_rc=0,
            dc_dat_path=str(dat_f), dc_msg_path=str(msg_f), dc_stdout_path=str(out_f),
            inp_path=fix["n1_inp"], uel_path=fix["uel_p"], manifest_sha256=fix["prov"]["manifest_sha256"],
            launch_epoch=fix["t0"] - 10.0, solver_process_exited=True, expected_uel_sha256=EXPECTED_UEL_SHA,
        )
        assert res["passed"] is True, res["reasons"]

    # Negative 1: Abbreviated synthetic .dat missing ANALYSIS DATACHECK COMPLETE
    fake_dat = tmp_path / "fake.dat"
    fake_dat.write_text("synthetic minimal output only\n", encoding="utf-8")
    r1 = pipe.verify_hpc_datacheck_strict_v2(
        "n1", "PK_C3_STAGE_N1_C0_CONSTR_DC", 0, str(fake_dat), fix["msg_n1"], fix["out_n1"],
        fix["n1_inp"], fix["uel_p"], fix["prov"]["manifest_sha256"], launch_epoch=fix["t0"] - 10.0,
    )
    assert r1["passed"] is False and any("ANALYSIS DATACHECK COMPLETE" in x for x in r1["reasons"])

    # Negative 2: Team-SolidSQUAD MSG header + localhost 9999 FlexNet stdout rejected
    bad_msg = tmp_path / "bad_lic.msg"
    bad_msg.write_text("For use by Team-SolidSQUAD under license from Dassault Systemes.\n", encoding="utf-8")
    bad_out = tmp_path / "bad_lic_out.txt"
    bad_out.write_text("1 tokens out of 9999 checked out from Flexnet server localhost.\nAbaqus JOB PK_C3_STAGE_N1_C0_CONSTR_DC COMPLETED\n", encoding="utf-8")
    r2 = pipe.verify_hpc_datacheck_strict_v2(
        "n2", "PK_C3_STAGE_N1_C0_CONSTR_DC", 0, fix["dat_n1"], str(bad_msg), str(bad_out),
        fix["n1_inp"], fix["uel_p"], fix["prov"]["manifest_sha256"], launch_epoch=fix["t0"] - 10.0,
    )
    assert r2["passed"] is False
    assert any("Unauthorized attribution" in x for x in r2["reasons"])
    assert any("localhost" in x for x in r2["reasons"])

    # Negative 3: Stale .dat (mtime < launch_epoch - 1.0)
    r3 = pipe.verify_hpc_datacheck_strict_v2(
        "n3", "PK_C3_STAGE_N1_C0_CONSTR_DC", 0, fix["dat_n1"], fix["msg_n1"], fix["out_n1"],
        fix["n1_inp"], fix["uel_p"], fix["prov"]["manifest_sha256"], launch_epoch=time.time() + 100.0,
    )
    assert r3["passed"] is False and any("stale DAT" in x for x in r3["reasons"])

    # Negative 4: Solve precondition rejects modified input deck after datacheck receipt
    shutil.copyfile(fix["n1_inp"], fix["n1_inp"] + ".bak")
    with open(fix["n1_inp"], "a", encoding="utf-8") as fh:
        fh.write("** MUTATED AFTER DATACHECK\n")
    r4 = pipe.verify_datacheck_receipt_for_solve(fix["n1_rcpt_p"], str(pkg_copy), fix["n1_inp"], fix["uel_p"])
    assert r4["authorized"] is False
    shutil.copyfile(fix["n1_inp"] + ".bak", fix["n1_inp"])


def test_pkg309_attempt_isolation_and_csv_freshness(tmp_path):
    pipe = _load("p309_pipe3", os.path.join(PKG309_DIR, "stage_n_hpc_pipeline.py"))
    pkg_copy = tmp_path / "pkg309"
    shutil.copytree(PKG309_DIR, str(pkg_copy))
    fix = _make_valid_donor_fixture(tmp_path, pipe, pkg_copy)

    # Attempt dir must refuse pre-existing artifacts and duplicate step_key
    ledger_p = str(tmp_path / "ledger.json")
    att1 = str(tmp_path / "att_unique_1")
    att2 = str(tmp_path / "att_unique_2")
    pipe.prepare_immutable_attempt_dir(att1, ledger_p, "id1", "N1_DC", {"ok": True})
    with pytest.raises(RuntimeError, match="once-only reservation"):
        pipe.prepare_immutable_attempt_dir(att2, ledger_p, "id2", "N1_DC", {"dup": True})

    dirty_att = tmp_path / "dirty_att"
    dirty_att.mkdir()
    (dirty_att / "stale.lck").write_text("1", encoding="utf-8")
    with pytest.raises(RuntimeError, match="FRESHNESS"):
        pipe.prepare_immutable_attempt_dir(str(dirty_att), ledger_p, "id3", "N1_SOLVE", {})

    # CSV promotion rejects stale mtime
    with pytest.raises(RuntimeError, match="stale solver CSV"):
        pipe.collect_and_promote_fresh_solver_csvs(fix["att_dir"], fix["job"], time.time() + 100.0, fix["sta_p"])

    # CSV promotion rejects missing required solver CSV
    empty_att = tmp_path / "empty_att"
    empty_att.mkdir()
    with pytest.raises(RuntimeError, match="missing required solver CSV"):
        pipe.collect_and_promote_fresh_solver_csvs(str(empty_att), fix["job"], fix["t0"], fix["sta_p"])


def test_pkg309_accepted_increment_watchdog_kills_u_chatter(tmp_path):
    pipe = _load("p309_pipe4", os.path.join(PKG309_DIR, "stage_n_hpc_pipeline.py"))
    sta_u = tmp_path / "chatter.sta"
    log_u = tmp_path / "chatter_stdout.txt"

    # Subprocess writes only U-cutback lines every 0.1s while printing to stdout (simulates livelock)
    script_u = (
        "import time, sys; "
        "p = sys.argv[1]; "
        "[ (open(p, 'a').write('   1   1  1U   0  2  2  1.0  0.01  0.01\\n'), print('U', flush=True), time.sleep(0.1)) for _ in range(100) ]"
    )
    res_kill = pipe.monitor_hpc_command_with_accepted_increment_watchdog(
        [sys.executable, "-c", script_u, str(sta_u)],
        work_dir=str(tmp_path),
        stdout_log_path=str(log_u),
        sta_path=str(sta_u),
        inactivity_limit_s=0.6,
        total_wall_limit_s=10.0,
        poll_interval_s=0.1,
        enforce_accepted_increment_watchdog=True,
    )
    assert res_kill["timed_out_reason"] is not None
    assert res_kill["process_tree_terminated"] is True
    assert "ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED" in res_kill["timed_out_reason"]

    # Real advancing accepted increments finish cleanly with zero watchdog kill
    sta_ok = tmp_path / "ok.sta"
    log_ok = tmp_path / "ok_stdout.txt"
    script_ok = (
        "import time, sys; "
        "p = sys.argv[1]; "
        "[ (open(p, 'a').write(f'   1   {i}   1   0  1  1  1.0  0.1  0.1\\n'), time.sleep(0.15)) for i in range(1, 5) ]"
    )
    res_ok = pipe.monitor_hpc_command_with_accepted_increment_watchdog(
        [sys.executable, "-c", script_ok, str(sta_ok)],
        work_dir=str(tmp_path),
        stdout_log_path=str(log_ok),
        sta_path=str(sta_ok),
        inactivity_limit_s=2.0,
        total_wall_limit_s=10.0,
        poll_interval_s=0.05,
        enforce_accepted_increment_watchdog=True,
    )
    assert res_ok["timed_out_reason"] is None
    assert res_ok["process_tree_terminated"] is False
    assert res_ok["returncode"] == 0
    assert pipe.count_accepted_sta_increments(str(sta_ok)) == 4


def test_pkg309_donor_transfer_and_end_to_end_control_flow(tmp_path):
    pipe = _load("p309_pipe5", os.path.join(PKG309_DIR, "stage_n_hpc_pipeline.py"))
    pkg_copy = tmp_path / "pkg309"
    shutil.copytree(PKG309_DIR, str(pkg_copy))
    fix = _make_valid_donor_fixture(tmp_path, pipe, pkg_copy)

    # Full positive control flow from N1_DATACHECK_RECEIPT -> N2_SOLVE_AUTHORIZED
    res = pipe.execute_n1_to_n2_control_flow(
        pkg_dir=str(pkg_copy),
        n1_dc_receipt_path=fix["n1_rcpt_p"],
        n1_inp_path=fix["n1_inp"],
        n1_attempt_dir=fix["att_dir"],
        n1_job_prefix=fix["job"],
        n1_launch_epoch=fix["t0"],
        n1_sta_path=fix["sta_p"],
        n1_json_path=fix["n1_json_p"],
        n2_transfer_manifest_path=fix["tm_p"],
        n2_inp_path=fix["n2_inp"],
        n2_dc_receipt_path=fix["n2_rcpt_p"],
        expected_uel_sha256=EXPECTED_UEL_SHA,
    )
    assert res["passed"] is True, res
    assert res["stage"] == "N2_SOLVE_AUTHORIZED"

    # Negative donor 1: valid booleans but raw npz contains d > 1.0 -> REJECT!
    npz_bad = os.path.join(str(tmp_path), "bad_donor.npz")
    d_bad = np.zeros(4812, dtype=np.float64)
    d_bad[0] = 1.00001
    _write_complete_donor_npz(npz_bad, d_bad)
    n1_data = json.load(open(fix["n1_json_p"], "r", encoding="utf-8"))
    n1_data["provenance"]["terminal_donor_state_npz"] = npz_bad
    n1_data["provenance"]["terminal_donor_state_sha256"] = _sha256(npz_bad)
    with open(fix["n1_json_p"], "w", encoding="utf-8") as fh:
        json.dump(n1_data, fh, indent=2)
    r_bad = pipe.verify_n1_donor_acceptance_complete_v2(fix["n1_json_p"])
    assert r_bad["eligible"] is False and any("exact [0.0, 1.0]" in x for x in r_bad["reasons"])

    # Negative donor 2: incomplete npz missing required arrays -> REJECT!
    npz_inc = os.path.join(str(tmp_path), "inc_donor.npz")
    np.savez(npz_inc, d_term=np.zeros(4812))
    n1_data["provenance"]["terminal_donor_state_npz"] = npz_inc
    n1_data["provenance"]["terminal_donor_state_sha256"] = _sha256(npz_inc)
    with open(fix["n1_json_p"], "w", encoding="utf-8") as fh:
        json.dump(n1_data, fh, indent=2)
    r_inc = pipe.verify_n1_donor_acceptance_complete_v2(fix["n1_json_p"])
    assert r_inc["eligible"] is False and any("missing required arrays" in x for x in r_inc["reasons"])

    # Restore valid donor and test N2 future-frame / K2 / healing rejection
    n1_data["provenance"]["terminal_donor_state_npz"] = fix["npz_p"]
    n1_data["provenance"]["terminal_donor_state_sha256"] = _sha256(fix["npz_p"])
    with open(fix["n1_json_p"], "w", encoding="utf-8") as fh:
        json.dump(n1_data, fh, indent=2)

    tm = json.load(open(fix["tm_p"], "r", encoding="utf-8"))
    tm["causal_f1852_indicator"]["uses_future_frames"] = True
    tm["causal_f1852_indicator"]["historical_K2_donor_allowed"] = True
    tm["common_point_sampled_audit_L0_COMMONPOINT_01_03"]["overall_min_diff_all_sets"] = -1.0e-3
    with open(fix["tm_p"], "w", encoding="utf-8") as fh:
        json.dump(tm, fh, indent=2)
    r_tm = pipe.verify_n2_transfer_manifest_strict(fix["tm_p"], fix["n1_json_p"], fix["n2_inp"])
    assert r_tm["valid"] is False
    assert any("uses_future_frames" in x for x in r_tm["reasons"])
    assert any("historical_K2_donor_allowed" in x for x in r_tm["reasons"])
    assert any("Common-point" in x for x in r_tm["reasons"])


def test_pkg309_corrected_science_audits_and_r2_figures():
    sc = json.load(open(SCIENCE_JSON, "r", encoding="utf-8"))
    ea = sc["investigation_A_energy_consistency"]
    assert ea["issue_status"] == "OPEN"
    assert ea["j2_field_snapshot_source"]["independent_e_el_max_diff_vs_uel_csv_kNmm"] < 1.0e-8
    assert ea["j2_field_snapshot_source"]["independent_e_fr_max_diff_vs_uel_csv_kNmm"] < 1.0e-8

    tail = ea["j2_dense_tail_incs_2_to_33"]
    c = tail["isolated_components_mJ"]
    assert math.isclose(c["m3_history_h_minus_psi_plus"], c["m3a_history_freeze_h_minus_psi_plus_end"] + c["m3b_backward_euler_h_endpoint_lag"], abs_tol=1e-12)
    closed = c["m1_centroid_vs_gp_psi0"] + c["m2_tensile_split_vs_psi0"] + c["m3_history_h_minus_psi_plus"] + c["m4_lam_trap_work"] + c["m5_finite_inc_quad_remainder"]
    assert math.isclose(closed, tail["signed_cumulative_gap_mJ"], abs_tol=1e-11)

    eb = sc["investigation_B_c22_rupture_and_post_severance"]
    assert eb["c22_validation_classification"] == "HISTORICAL_FAILED_FORCE_CONTINUITY_GATE_WITH_APPARENT_SEVERANCE_NOT_CERTIFIED_COMPLETION"
    assert "PRESENT_REMOTE_ONLY" in eb["evidence_classification"]["hpc_1425070_raw_inp_odb_c21_c60"]
    assert "retrospective" in eb["retrospective_potential_avoided_costs_NOT_realized_savings"]["classification"].lower()

    ec = sc["investigation_C_literature_stiffness_scaling"]
    assert ec["issue_status"] == "LEADING_ORDER_STIFFNESS_SCALING_EXPLANATION_EXACT_NONLINEAR_EQUIVALENCE_NOT_CLAIMED"
    assert "Section 4.6" in ec["source_verification_audit_C_LITERATURE_01_02"]["ambati_2015_section_correction"]["citation"]
    assert ec["source_verification_audit_C_LITERATURE_01_02"]["ambati_2015_section_correction"]["earlier_section_54_error_corrected"] is True
    assert "UNINSPECTED_IN_PRIMARY_PDF" in ec["source_verification_audit_C_LITERATURE_01_02"]["ambati_2015_section_correction"]["primary_pdf_local_inspection_status"]
    fem = ec["reproducible_linear_fem_audit_C_LITERATURE_04"]["fem_c3_pstrain"]
    assert fem["kff_sym_err_inf"] < 1.0e-11
    assert fem["kff_solve_res_inf"] < 1.0e-12

    for base in (
        "fig_case3_pkg309_energy_variational_decomposition_r2",
        "fig_case3_pkg309_c22_potential_avoided_cost_r2",
        "fig_case3_pkg309_literature_stiffness_scaling_r2",
    ):
        for ext in ("png", "pdf"):
            fp = os.path.join(REPO_ROOT, "results", "figures", base + "." + ext)
            assert os.path.isfile(fp) and os.path.getsize(fp) > 5000
