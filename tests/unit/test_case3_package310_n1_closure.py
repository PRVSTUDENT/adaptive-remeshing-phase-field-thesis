# -*- coding: utf-8 -*-
"""
tests/unit/test_case3_package310_n1_closure.py
==============================================
Positive & negative verification suite for Package 310 N1-readiness closure and R3 label fixes
(0 Abaqus runs, 0 HPC SSH/PBS; preserves 199a50dec & Packages 304/307/308/309 untouched).
"""

from __future__ import division, print_function

import hashlib
import importlib.util
import json
import os
import shutil
import sys
import time

import pytest

sys.dont_write_bytecode = True

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG310_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "310_method_c_case3_stage_n1_hpc_closure")
PKG290_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "290_method_c_case3")
READINESS_JSON = os.path.join(REPO_ROOT, "results", "validation", "case3_stage_n1_pkg310_hpc_closure_readiness.json")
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


def _make_n1_attempt_fixture(tmp_path, closure_mod, pkg_copy):
    t0 = time.time() - 5.0
    dc_att = tmp_path / "att_n1_dc_001"
    dc_att.mkdir()
    solve_att = tmp_path / "att_n1_solve_001"
    solve_att.mkdir()
    ledger_p = str(tmp_path / "hpc_stage_n1_once_only_ledger.json")

    dc_att_dir = str(tmp_path / "att_n1_dc_locked")
    closure_mod.prepare_immutable_attempt_dir(dc_att_dir, ledger_p, "n1_dc_001", "N1_DC", "RES_N1_DC_001", {"ok": True})
    dc_inp = os.path.join(dc_att_dir, "PK_C3_STAGE_N1_C0_CONSTR.inp")
    dc_uel = os.path.join(dc_att_dir, "f42_mixed_uel_v3_r2.for")
    shutil.copyfile(os.path.join(str(pkg_copy), "PK_C3_STAGE_N1_C0_CONSTR.inp"), dc_inp)
    shutil.copyfile(os.path.join(str(pkg_copy), "f42_mixed_uel_v3_r2.for"), dc_uel)

    dat_f = os.path.join(dc_att_dir, "PK_C3_STAGE_N1_C0_CONSTR_DC.dat")
    msg_f = os.path.join(dc_att_dir, "PK_C3_STAGE_N1_C0_CONSTR_DC.msg")
    out_f = os.path.join(dc_att_dir, "PK_C3_STAGE_N1_C0_CONSTR_DC_wrapper_stdout.txt")
    shutil.copyfile(os.path.join(PKG290_DIR, "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4_DC.dat"), dat_f)
    shutil.copyfile(os.path.join(PKG290_DIR, "PK_METHOD_C_CASE3_CYCLE3_REFINED_JOB4_DC.msg"), msg_f)
    with open(out_f, "w", encoding="utf-8") as fh:
        fh.write("Abaqus JOB PK_C3_STAGE_N1_C0_CONSTR_DC COMPLETED\n")

    exec_rec_p = os.path.join(dc_att_dir, "PK_C3_STAGE_N1_C0_CONSTR_DC_exec_record.json")
    with open(exec_rec_p, "w", encoding="utf-8") as fh:
        json.dump({
            "attempt_id": "n1_dc_001",
            "reservation_id": "RES_N1_DC_001",
            "pid": 12345,
            "returncode": 0,
            "launch_epoch": t0,
            "exit_epoch": time.time(),
            "solver_process_exited": True,
            "descendants_verified_dead": True,
            "timed_out_reason": None,
            "stdout_log_path": out_f,
            "stdout_sha256": _sha256(out_f),
        }, fh, indent=2)

    prov = closure_mod.verify_package_provenance(str(pkg_copy), expected_uel_sha256=EXPECTED_UEL_SHA)
    assert prov["verified"] is True
    rcpt = closure_mod.verify_hpc_datacheck_strict_v3(
        attempt_id="n1_dc_001", reservation_id="RES_N1_DC_001", attempt_dir=dc_att_dir,
        dc_job="PK_C3_STAGE_N1_C0_CONSTR_DC", dc_dat_path=dat_f, dc_msg_path=msg_f, dc_stdout_path=out_f,
        attempt_inp_path=dc_inp, attempt_uel_path=dc_uel, manifest_sha256=prov["manifest_sha256"],
        exec_record_path=exec_rec_p, expected_uel_sha256=EXPECTED_UEL_SHA, expected_inp_sha256=_sha256(dc_inp),
    )
    assert rcpt["passed"] is True, rcpt["reasons"]
    rcpt_p = str(tmp_path / "N1_DATACHECK_RECEIPT.json")
    with open(rcpt_p, "w", encoding="utf-8") as fh:
        json.dump(rcpt, fh, indent=2)
    closure_mod.update_ledger_lifecycle(ledger_p, "N1_DC", "n1_dc_001", "RES_N1_DC_001", "COMPLETED")

    solve_inp = str(solve_att / "PK_C3_STAGE_N1_C0_CONSTR.inp")
    solve_uel = str(solve_att / "f42_mixed_uel_v3_r2.for")
    shutil.copyfile(dc_inp, solve_inp)
    shutil.copyfile(dc_uel, solve_uel)

    return {
        "t0": t0, "dc_att_dir": dc_att_dir, "ledger_p": ledger_p, "dc_inp": dc_inp, "dc_uel": dc_uel,
        "dat_f": dat_f, "msg_f": msg_f, "out_f": out_f, "exec_rec_p": exec_rec_p,
        "rcpt_p": rcpt_p, "prov": prov, "solve_att": str(solve_att), "solve_inp": solve_inp, "solve_uel": solve_uel,
    }


def test_pkg310_frozen_baselines_preserved_and_separate_n2_checklist():
    b308 = _load("p310_b308", os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n_hpc_package308.py"))
    b309 = _load("p310_b309", os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n_hpc_package309.py"))
    b310 = _load("p310_b310", os.path.join(REPO_ROOT, "scripts", "validation", "build_case3_stage_n1_hpc_package310.py"))
    assert b308.verify_frozen_pkg307_untouched()["all_match"] is True
    for rel, exp in b309.FROZEN_PKG308_EXPECTED_SHA.items():
        assert _sha256(os.path.join(REPO_ROOT, rel.replace("/", os.sep))) == exp
    assert _sha256(os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "309_method_c_case3_stage_n_hpc_hardened", "PACKAGE_MANIFEST.json")) == b310.FROZEN_PKG309_MANIFEST_SHA
    assert _sha256(b310.PKG304_UEL) == EXPECTED_UEL_SHA

    rd = json.load(open(READINESS_JSON, "r", encoding="utf-8"))
    assert rd["telegram_notification_contract"] == "UNRESOLVED"
    assert rd["execution_counts"]["cumulative_pbs_submissions_preserved"] == 113
    chk = json.load(open(os.path.join(PKG310_DIR, "N2_CONDITIONAL_REQUIREMENTS_CHECKLIST.json"), "r", encoding="utf-8"))
    ids = {it["id"] for it in chk["items"]}
    assert "P309-HPC-DONOR-02" in ids and "P309-HPC-TRANSFER-02" in ids


def test_pkg310_receipt_reopens_and_rejects_stale_cross_job_and_tampered_copies(tmp_path):
    cl = _load("p310_cl1", os.path.join(PKG310_DIR, "stage_n1_hpc_closure.py"))
    pkg_copy = tmp_path / "pkg310"
    shutil.copytree(PKG310_DIR, str(pkg_copy))
    fix = _make_n1_attempt_fixture(tmp_path, cl, pkg_copy)

    # Positive solve precondition pass
    ok = cl.verify_datacheck_receipt_for_solve_v3(
        fix["rcpt_p"], str(pkg_copy), fix["ledger_p"],
        "PK_C3_STAGE_N1_C0_CONSTR_DC", "RES_N1_DC_001",
        fix["solve_inp"], fix["solve_uel"], expected_uel_sha256=EXPECTED_UEL_SHA,
    )
    assert ok["authorized"] is True, ok["reasons"]

    # Negative 1 (P309-HPC-PROCESS-01): missing exec_record rejected (no default solver_process_exited=True)
    r_no_exec = cl.verify_hpc_datacheck_strict_v3(
        "n1_dc_001", "RES_N1_DC_001", fix["dc_att_dir"], "PK_C3_STAGE_N1_C0_CONSTR_DC",
        fix["dat_f"], fix["msg_f"], fix["out_f"], fix["dc_inp"], fix["dc_uel"],
        fix["prov"]["manifest_sha256"], exec_record_path=None, expected_uel_sha256=EXPECTED_UEL_SHA,
    )
    assert r_no_exec["passed"] is False and any("P309-HPC-PROCESS-01" in x for x in r_no_exec["reasons"])

    # Negative 2 (P309-HPC-RECEIPT-01): cross-job & cross-reservation receipts rejected
    bad_job = cl.verify_datacheck_receipt_for_solve_v3(
        fix["rcpt_p"], str(pkg_copy), fix["ledger_p"],
        "OTHER_JOB_DC", "RES_N1_DC_001", fix["solve_inp"], fix["solve_uel"],
    )
    assert bad_job["authorized"] is False and any("Cross-job" in x for x in bad_job["reasons"])
    bad_res = cl.verify_datacheck_receipt_for_solve_v3(
        fix["rcpt_p"], str(pkg_copy), fix["ledger_p"],
        "PK_C3_STAGE_N1_C0_CONSTR_DC", "WRONG_RES_ID", fix["solve_inp"], fix["solve_uel"],
    )
    assert bad_res["authorized"] is False and any("Cross-reservation" in x for x in bad_res["reasons"])

    # Negative 3 (P309-HPC-RECEIPT-01): tampering reopened DAT in original attempt dir rejected!
    shutil.copyfile(fix["dat_f"], fix["dat_f"] + ".bak")
    with open(fix["dat_f"], "a", encoding="utf-8") as fh:
        fh.write("\nTAMPERED\n")
    tamper_dat = cl.verify_datacheck_receipt_for_solve_v3(
        fix["rcpt_p"], str(pkg_copy), fix["ledger_p"],
        "PK_C3_STAGE_N1_C0_CONSTR_DC", "RES_N1_DC_001", fix["solve_inp"], fix["solve_uel"],
    )
    assert tamper_dat["authorized"] is False and any("dc_dat_path" in x for x in tamper_dat["reasons"])
    shutil.copyfile(fix["dat_f"] + ".bak", fix["dat_f"])

    # Negative 4 (P309-HPC-COPY-01): altering executed attempt UEL copy before solve rejected!
    shutil.copyfile(fix["solve_uel"], fix["solve_uel"] + ".bak")
    with open(fix["solve_uel"], "a", encoding="utf-8") as fh:
        fh.write("C TAMPERED\n")
    tamper_uel = cl.verify_datacheck_receipt_for_solve_v3(
        fix["rcpt_p"], str(pkg_copy), fix["ledger_p"],
        "PK_C3_STAGE_N1_C0_CONSTR_DC", "RES_N1_DC_001", fix["solve_inp"], fix["solve_uel"],
    )
    assert tamper_uel["authorized"] is False and any("uel" in x.lower() for x in tamper_uel["reasons"])
    shutil.copyfile(fix["solve_uel"] + ".bak", fix["solve_uel"])


def test_pkg310_watchdog_unique_increments_and_descendant_kill(tmp_path):
    cl = _load("p310_cl2", os.path.join(PKG310_DIR, "stage_n1_hpc_closure.py"))

    # P309-HPC-WATCHDOG-02: duplicate lines & U cutbacks cannot inflate unique count!
    sta_dup = tmp_path / "dup.sta"
    sta_dup.write_text(
        "   1   1   1   0  1  1  1.0  1.0  1.0\n"
        "   1   1   1   0  1  1  1.0  1.0  1.0\n"
        "   2   1  1U   0  2  2  1.0  0.1  0.1\n"
        "   2   1   2   0  3  3  1.1  0.2  0.2\n"
        "   2   1   2   0  3  3  1.1  0.2  0.2\n",
        encoding="utf-8",
    )
    assert cl.parse_unique_accepted_sta_increments(str(sta_dup)) == [(1, 1), (2, 1)]

    # Live subprocess spawns a child sleeper AND repeatedly writes duplicate (1, 1) STA lines
    sta_loop = tmp_path / "dup_loop.sta"
    log_loop = tmp_path / "dup_loop.log"
    rec_loop = tmp_path / "dup_loop_exec.json"
    script_dup_tree = (
        "import subprocess, sys, time; "
        "p = sys.argv[1]; "
        "ch = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
        "[ (open(p, 'a').write('   1   1   1   0  1  1  1.0 1.0 1.0\\n'), time.sleep(0.1)) for _ in range(100) ]"
    )
    res_kill = cl.monitor_hpc_command_with_unique_increment_watchdog(
        [sys.executable, "-c", script_dup_tree, str(sta_loop)],
        work_dir=str(tmp_path), stdout_log_path=str(log_loop), sta_path=str(sta_loop),
        inactivity_limit_s=0.6, total_wall_limit_s=10.0, poll_interval_s=0.1,
        exec_record_out=str(rec_loop), attempt_id="dup_tree", reservation_id="RES_DUP",
    )
    assert res_kill["timed_out_reason"] is not None and "UNIQUE_ACCEPTED_INCREMENT" in res_kill["timed_out_reason"]
    assert res_kill["process_tree_terminated"] is True
    assert res_kill["descendants_verified_dead"] is True
    assert os.path.isfile(str(rec_loop))


def test_pkg310_ledger_lifecycle_and_n1_raw_output_collection(tmp_path):
    cl = _load("p310_cl3", os.path.join(PKG310_DIR, "stage_n1_hpc_closure.py"))
    pkg_copy = tmp_path / "pkg310"
    shutil.copytree(PKG310_DIR, str(pkg_copy))
    fix = _make_n1_attempt_fixture(tmp_path, cl, pkg_copy)

    # Atomic N1_SOLVE reservation & duplicate reservation block
    solve_dir = str(tmp_path / "n1_solve_run")
    cl.prepare_immutable_attempt_dir(solve_dir, fix["ledger_p"], "n1_solve_001", "N1_SOLVE", "RES_N1_SOLVE_001", {"ok": True})
    with pytest.raises(RuntimeError, match="duplicate reservation"):
        cl.prepare_immutable_attempt_dir(str(tmp_path / "n1_solve_dup"), fix["ledger_p"], "n1_solve_002", "N1_SOLVE", "RES_N1_SOLVE_002", {})

    t0 = time.time() - 2.0
    job = "PK_C3_STAGE_N1_C0_CONSTR"
    for ext in (".sta", ".msg", ".dat", ".fil", ".odb"):
        p = os.path.join(solve_dir, job + ext)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("   1   1   1   0  1  1  1.0  1.0  1.0\n" if ext == ".sta" else "RAW_" + ext)
    for csv_fn in ("uel_energy_balance.csv", "uel_u5_state_audit.csv"):
        with open(os.path.join(solve_dir, csv_fn), "w", encoding="utf-8") as fh:
            fh.write("step,inc,val\n1,1,0.1\n")

    man_out = str(tmp_path / "N1_RAW_OUTPUT_RETRIEVAL_MANIFEST.json")
    man = cl.collect_and_manifest_n1_raw_outputs(solve_dir, job, t0, os.path.join(solve_dir, job + ".sta"), man_out)
    assert man["ready_for_frozen_n1_audit"] is True
    assert set(man["raw_solver_artifacts"].keys()) == {".sta", ".msg", ".dat", ".fil", ".odb"}

    # Negative: deleting .odb causes retrieval contract to fail closed
    os.remove(os.path.join(solve_dir, job + ".odb"))
    with pytest.raises(RuntimeError, match="N1 raw output collection failed"):
        cl.collect_and_manifest_n1_raw_outputs(solve_dir, job, t0, os.path.join(solve_dir, job + ".sta"), man_out)


def test_pkg310_r3_label_corrections_and_figures():
    tex = open(os.path.join(REPO_ROOT, "docs", "validation", "thesis_draft_case3_method_c_section_r3.tex"), "r", encoding="utf-8").read()
    assert r"\psi_{+,\mathrm{end}} - \psi_{+,\mathrm{mid}}" in tex
    assert "algebraically closing" in tex.lower()
    assert "reconstructed history" in tex.lower()
    assert "conditional on the unconfirmed thickness normalization" in tex
    assert "failed the continuity gate and required diagnostic termination" in tex

    for base in ("fig_case3_pkg310_energy_variational_decomposition_r3", "fig_case3_pkg310_literature_stiffness_scaling_r3"):
        for ext in ("png", "pdf"):
            fp = os.path.join(REPO_ROOT, "results", "figures", base + "." + ext)
            assert os.path.isfile(fp) and os.path.getsize(fp) > 5000
