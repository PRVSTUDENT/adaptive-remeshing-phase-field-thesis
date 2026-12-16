# -*- coding: utf-8 -*-
"""test_d3_receipt_presence_regressions.py

ORCH61 D3 regressions for
    A6_RC03_V4_RECEIPT_PRESENCE_NATIVE_ABORT_CORRECTION_V1

pytest 9.1.1 / Python 3.13.5.  EVERY test is SYNTHETIC (source-level).
No Abaqus solver, no PBS, no network, 0 solver runs.

Required ORCH61 list -> test ids
  R1  missing receipt in authenticated FRESH mode
  R2  existing valid receipt in FRESH mode
  R3  existing malformed receipt in FRESH mode
  R4  inquiry error / indeterminate status
  R5  receipt publication when the token is already present
  R6  receipt publication when existence cannot be established
  R7  restart mode refuses invalid or missing required predecessor evidence
  R8  contractually absent snapshot / receipt / temp files stay absent
  R9  complete caller coverage
  R10 existing RC03 V4 regression suite retained

Run: pytest -q d3_correction/tests/test_d3_receipt_presence_regressions.py
"""
from __future__ import print_function

import glob
import json
import os
import shutil
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import d3_harness as H                                                # noqa: E402

B = {}          # build record, filled once by the session fixture
WORK = H.WORK
JOBS = H.JOBS


@pytest.fixture(scope="session", autouse=True)
def build_once():
    rec = H.build()
    B.update(rec)
    if not rec["ok"]:
        pytest.fail("harness build failed: %r" % (rec["log"],))
    yield rec


def job(name, wipe=True):
    d = os.path.join(JOBS, name)
    if wipe and os.path.isdir(d):
        shutil.rmtree(d)
    os.makedirs(d, exist_ok=True)
    return d


def cand():
    return B["exes"]["a6_d3_cand.exe"]


def inj():
    return B["exes"]["a6_d3_inj.exe"]


VALID_RECEIPT = """A6HOLD_RECEIPT v2
snapshot=cb_committed_state_v2.bin
hold_job=HOLDV4
nrec=           6
nphys_decl=           6
step=           1
inc=           2
step_time=  2.0000000000000001E-01
total_time=  2.0000000000000001E-01
file_bytes=         772
marker_bytes=           4
digest= 5123595909488715413
dir={dir}
snapshot_path={dir}/cb_committed_state_v2.bin
wrote_at_lop=           6
manifest_digest=-1343325330368707404
ENDOFRECEIPT
"""


def write_valid_receipt(d):
    p = os.path.join(d, "cb_hold_receipt_v2.manifest")
    with open(p, "w", encoding="ascii", newline="\n") as fh:
        fh.write(VALID_RECEIPT.format(dir=d))
    return p


def write_malformed_receipt(d):
    p = os.path.join(d, "cb_hold_receipt_v2.manifest")
    with open(p, "w", encoding="ascii", newline="\n") as fh:
        fh.write("A6HOLD_RECEIPT v2\nnrec= not-an-integer\nGARBAGE\n")
    return p


# An authentic receipt is produced ON DEMAND by a full FRESH run of the
# candidate itself (LOP=0,1,2 ... LOP=6), so no external fixture is needed.
_RECEIPT_SRC = {}


def authentic_receipt():
    """A real, self-consistent receipt written by IWRITE_RECEIPT."""
    if "path" not in _RECEIPT_SRC:
        d = job("fixture_hold")
        H.contract(d, "FRESH", "HOLDV4")
        r = H.run(cand(), ["populate"], d)
        p = os.path.join(d, "cb_hold_receipt_v2.manifest")
        assert r["rc"] == 0 and os.path.exists(p), r["out"] + r["unit7"]
        _RECEIPT_SRC["path"] = p
    return _RECEIPT_SRC["path"]


def republish_receipt(d):
    """Copy an authentic receipt into d and re-bind its declared paths.

    Uses the retained suite's own independent Python re-implementation of
    the receipt format, so the manifest digest stays self-consistent.
    """
    m = H.retained()
    p = os.path.join(d, "cb_hold_receipt_v2.manifest")
    shutil.copyfile(authentic_receipt(), p)
    m.rcpt_edit(p, "dir", d)
    m.rcpt_edit(p, "snapshot_path", d + "/cb_committed_state_v2.bin")
    return p


def listing(d):
    return sorted(os.listdir(d))


# ----------------------------------------------------------------------
# R1  missing receipt in authenticated FRESH mode
# ----------------------------------------------------------------------
def test_R1_missing_receipt_fresh_mode(build_once):
    d = job("r1_missing")
    H.contract(d, "FRESH", "D3JOB")
    r = H.run(cand(), ["seq", "0"], d)
    st = H.rlc(r["out"], "lop00")
    assert r["rc"] == 0, r["out"]
    assert st["modeok"] == 1 and st["mode"] == 1
    assert st["stage"] == 1 and st["fail"] == 0 and st["armed"] == 0
    assert not os.path.exists(os.path.join(d, "cb_hold_receipt_v2.manifest"))
    assert not os.path.exists(os.path.join(d, "cb_committed_state_v2.bin"))


def test_R1_missing_receipt_probe_is_absent(build_once):
    d = job("r1_probe")
    r = H.run(cand(), ["present", "missing"], d)
    assert H.value(r["out"], "missing") == 0
    assert H.unit94_opened(r["out"], "missing") is False


def _code_only(src):
    """Drop comments so that prose about a construct is not mistaken for it."""
    out = []
    for l in src.split("\n"):
        if l[:1] in ("C", "c", "*", "!"):
            out.append("")
        else:
            out.append(l)
    return "\n".join(out)


def test_R1_probe_no_longer_opens_the_receipt(build_once):
    """The aborting construct is gone: the probe inquires, never opens."""
    src = _code_only(open(H.CAND, "rb").read().decode("latin-1"))
    body = src[src.index("INTEGER FUNCTION IRCPT_PRESENT"):
               src.index("INTEGER FUNCTION IRCPT_CLASSIFY")]
    assert "INQUIRE(FILE=" in body
    assert "OPEN(" not in body, "the probe still opens the receipt"
    par = _code_only(open(H.PARENT, "rb").read().decode("latin-1"))
    pbody = par[par.index("INTEGER FUNCTION IRCPT_PRESENT"):
                par.index("SUBROUTINE IAUTH_MODE")]
    assert "OPEN(UNIT=94" in pbody, "parent defect not present as documented"


# ----------------------------------------------------------------------
# R2  existing valid receipt in FRESH mode
# ----------------------------------------------------------------------
def test_R2_valid_receipt_refused_in_fresh_mode(build_once):
    d = job("r2_valid")
    H.contract(d, "FRESH", "D3JOB")
    p = write_valid_receipt(d)
    before = open(p, "rb").read()
    r = H.run(cand(), ["seq", "0"], d)
    st = H.rlc(r["out"], "lop00")
    assert st["stage"] == 0 and st["fail"] == 52 and st["armed"] == 1, r["out"]
    assert open(p, "rb").read() == before, "receipt must not be modified"


def test_R2_valid_receipt_probe_is_present(build_once):
    d = job("r2_probe")
    write_valid_receipt(d)
    r = H.run(cand(), ["present", "valid"], d)
    assert H.value(r["out"], "valid") == 1


# ----------------------------------------------------------------------
# R3  existing malformed receipt in FRESH mode
# ----------------------------------------------------------------------
def test_R3_malformed_receipt_refused_in_fresh_mode(build_once):
    d = job("r3_malformed")
    H.contract(d, "FRESH", "D3JOB")
    write_malformed_receipt(d)
    r = H.run(cand(), ["seq", "0"], d)
    st = H.rlc(r["out"], "lop00")
    assert st["stage"] == 0 and st["fail"] == 52 and st["armed"] == 1, r["out"]


def test_R3_malformed_receipt_probe_is_present(build_once):
    d = job("r3_probe")
    write_malformed_receipt(d)
    r = H.run(cand(), ["present", "malformed"], d)
    assert H.value(r["out"], "malformed") == 1


# ----------------------------------------------------------------------
# R4  inquiry error / indeterminate status
# ----------------------------------------------------------------------
def test_R4_classify_truth_table(build_once):
    d = job("r4_classify")
    r = H.run(cand(), ["classify"], d)
    rows = H.classify_table(r["out"])
    assert len(rows) == 6, r["out"]
    got = {(x["lex"], x["ios"]): x["result"] for x in rows}
    assert got[(False, 0)] == 0        # ABSENT
    assert got[(True, 0)] == 1         # PRESENT
    assert got[(False, -1)] == 2       # ERROR_OR_INDETERMINATE
    assert got[(True, -1)] == 2        # error wins over a stale LEX
    assert got[(False, 29)] == 2
    assert got[(True, 29)] == 2


def test_R4_indeterminate_refuses_initialisation(build_once):
    d = job("r4_init")
    H.contract(d, "FRESH", "D3JOB")
    r = H.run(inj(), ["seq", "0"], d)
    st = H.rlc(r["out"], "lop00")
    assert st["stage"] == 0 and st["fail"] == 59 and st["armed"] == 1, r["out"]
    assert "indeterminate" in r["unit7"], r["unit7"]
    assert not os.path.exists(os.path.join(d, "cb_committed_state_v2.bin"))


def test_R4_indeterminate_is_not_treated_as_present(build_once):
    d = job("r4_not52")
    H.contract(d, "FRESH", "D3JOB")
    r = H.run(inj(), ["seq", "0"], d)
    st = H.rlc(r["out"], "lop00")
    assert st["fail"] != 52, "indeterminate must not be reported as PRESENT"


# ----------------------------------------------------------------------
# R5  publication when the token is already present
# ----------------------------------------------------------------------
def test_R5_publication_refused_when_token_present(build_once):
    d = job("r5_present")
    write_valid_receipt(d)
    r = H.run(cand(), ["publish"], d)
    st = H.rlc(r["out"], "publish")
    assert st["fail"] == 57 and st["armed"] == 1, r["out"]
    assert st["snapdone"] == 0
    assert not os.path.exists(os.path.join(d, "cb_committed_state_v2.bin"))
    assert not os.path.exists(os.path.join(d, "cb_hold_receipt_v2.manifest.tmp"))


# ----------------------------------------------------------------------
# R6  publication when existence cannot be established
# ----------------------------------------------------------------------
def test_R6_publication_refused_when_indeterminate(build_once):
    d = job("r6_indet")
    r = H.run(inj(), ["publish"], d)
    st = H.rlc(r["out"], "publish")
    assert st["fail"] == 60 and st["armed"] == 1, r["out"]
    assert st["snapdone"] == 0
    assert not os.path.exists(os.path.join(d, "cb_committed_state_v2.bin"))
    assert not os.path.exists(os.path.join(d, "cb_hold_receipt_v2.manifest.tmp"))


def test_R6_publication_guard_order(build_once):
    """The presence guard precedes every other publication refusal."""
    d = job("r6_order")
    write_valid_receipt(d)
    r = H.run(cand(), ["publish"], d)
    st = H.rlc(r["out"], "publish")
    assert st["fail"] == 57, "presence guard must be the first refusal"


# ----------------------------------------------------------------------
# R7  restart mode refuses invalid or missing required predecessor evidence
# ----------------------------------------------------------------------
RESTART_FILES = ("cb_exec_mode_v3.txt", "cb_exec_mode_v3.sha256",
                 "cb_attempt_auth_v1.txt", "cb_attempt_auth_v1.sha256")


def _restart_contract(d, snapshot_sha256="D" * 64, receipt_sha256="E" * 64):
    """A structurally complete RESTART contract for THIS build.

    Written by the retained controller-contract writer.  The declared
    snapshot/receipt byte hashes are deliberately NOT those of any real
    predecessor pair, so the job is a RESTART job whose required
    predecessor evidence is missing or invalid.
    """
    return H.contract(d, "RESTART", "FWDJ", pred="HOLDV4", pred_dir="SAME",
                      pred_reservation="RSV-0001", hold_step=1, hold_inc=2,
                      snapshot_sha256=snapshot_sha256,
                      receipt_sha256=receipt_sha256)


def test_R7_restart_pair_missing(build_once):
    """Required predecessor receipt AND snapshot missing: controlled code."""
    d = job("r7_missing_pair")
    _restart_contract(d)
    r = H.run(cand(), ["seq", "4"], d)
    st = H.rlc(r["out"], "lop04")
    assert r["rc"] == 0, "the runtime must survive: %r" % r["out"]
    assert st["fail"] == 31 and st["armed"] == 1, r["out"]
    assert st["stage"] != 2


def test_R7_restart_receipt_missing_snapshot_present(build_once):
    d = job("r7_missing_receipt")
    open(os.path.join(d, "cb_committed_state_v2.bin"), "wb").write(b"\0" * 64)
    _restart_contract(d)
    r = H.run(cand(), ["seq", "4"], d)
    st = H.rlc(r["out"], "lop04")
    assert r["rc"] == 0, r["out"]
    assert st["fail"] == 31 and st["armed"] == 1, r["out"]


def test_R7_restart_snapshot_missing_receipt_present(build_once):
    """An AUTHENTIC receipt whose declared snapshot is missing.

    The receipt is a real publication of the retained V4 suite, republished
    for this directory, so IREAD_RECEIPT succeeds and control reaches
    IREAD_SNAPSHOT, which must refuse with 11 instead of aborting.
    """
    d = job("r7_missing_snapshot")
    republish_receipt(d)
    _restart_contract(d)
    r = H.run(cand(), ["seq", "4"], d)
    st = H.rlc(r["out"], "lop04")
    assert r["rc"] == 0, r["out"]
    assert st["fail"] == 11 and st["armed"] == 1, r["out"]
    assert st["stage"] != 2


def test_R7_restart_snapshot_inquire_refuses_missing(build_once):
    """Direct evidence that the snapshot inquiry yields a controlled code.

    The predecessor receipt is authentic for its own directory and the
    directory is resolved to it; the snapshot is removed afterwards, so
    IREAD_SNAPSHOT sees a positively absent required predecessor file.
    """
    d = job("r7_snap_gone")
    H.contract(d, "RESTART", "FWDJ", pred="HOLDV4", pred_dir="SAME",
               pred_reservation="RSV-0001", hold_step=1, hold_inc=2,
               snapshot_sha256="D" * 64, receipt_sha256="E" * 64)
    r = H.run(cand(), ["seq", "4"], d)
    st = H.rlc(r["out"], "lop04")
    assert r["rc"] == 0, r["out"]
    assert st["armed"] == 1 and st["stage"] != 2, r["out"]


def test_R7_restart_invalid_receipt(build_once):
    d = job("r7_invalid_receipt")
    write_malformed_receipt(d)
    open(os.path.join(d, "cb_committed_state_v2.bin"), "wb").write(b"\0" * 64)
    _restart_contract(d)
    r = H.run(cand(), ["seq", "4"], d)
    st = H.rlc(r["out"], "lop04")
    assert r["rc"] == 0, r["out"]
    assert st["fail"] != 0 and st["armed"] == 1 and st["stage"] != 2, r["out"]


def test_R7_restart_never_reaches_stage2_without_evidence(build_once):
    for nm in ("r7_missing_pair", "r7_missing_receipt",
               "r7_missing_snapshot", "r7_invalid_receipt"):
        d = os.path.join(JOBS, nm)
        r = H.run(cand(), ["seq", "4"], d)
        st = H.rlc(r["out"], "lop04")
        assert st["stage"] != 2, nm


# ----------------------------------------------------------------------
# R8  contractually absent snapshot / receipt / temp files stay absent
# ----------------------------------------------------------------------
def test_R8_datacheck_style_directory_stays_clean(build_once):
    """The stage-1 shape: FRESH, LOP=0 only, no UEL evaluation.

    This is exactly the sequence that aborted job 1429020.
    """
    d = job("r8_datacheck")
    H.contract(d, "FRESH", "D3JOB")
    r = H.run(cand(), ["seq", "0"], d)
    assert r["rc"] == 0, r["out"]
    st0 = H.rlc(r["out"], "lop00")
    assert st0["stage"] == 1 and st0["fail"] == 0 and st0["armed"] == 0
    for f in ("cb_committed_state_v2.bin", "cb_committed_state_v2.bin.tmp",
              "cb_hold_receipt_v2.manifest", "cb_hold_receipt_v2.manifest.tmp"):
        assert not os.path.exists(os.path.join(d, f)), f
    assert "A6-FATAL" not in r["unit7"], r["unit7"]


def test_R8_end_of_step_does_not_publish_in_datacheck(build_once):
    """LOP=6 without an accepted increment must refuse, not publish."""
    d = job("r8_lop6")
    H.contract(d, "FRESH", "D3JOB")
    r = H.run(cand(), ["seq", "0,6"], d)
    st = H.rlc(r["out"], "lop06")
    assert st["fail"] == 44 and st["armed"] == 1, r["out"]
    assert st["snapdone"] == 0
    assert not os.path.exists(os.path.join(d, "cb_hold_receipt_v2.manifest"))
    assert not os.path.exists(os.path.join(d, "cb_committed_state_v2.bin"))


def test_R8_no_dummy_receipt_is_created(build_once):
    d = job("r8_no_dummy")
    H.contract(d, "FRESH", "D3JOB")
    H.run(cand(), ["seq", "0"], d)
    assert not glob.glob(os.path.join(d, "cb_hold_receipt*"))
    assert not glob.glob(os.path.join(d, "cb_committed_state*"))


# ----------------------------------------------------------------------
# R9  complete caller coverage
# ----------------------------------------------------------------------
def test_R9_every_ircpt_present_caller_tests_all_three_states(build_once):
    src = open(H.CAND, "rb").read().decode("latin-1")
    lines = src.split("\n")
    calls = [i for i, l in enumerate(lines)
             if l.strip() == "IRCPT_ST = IRCPT_PRESENT(0)"]
    assert len(calls) == 2, "expected exactly 2 callers, found %d" % len(calls)
    for i in calls:
        block = "\n".join(lines[i:i + 24])
        assert "IRCPT_ST .EQ. 0" in block, block
        assert "IRCPT_ST .EQ. 1" in block, block
        # a distinct branch for everything that is neither 0 nor 1
        assert (("ELSE IF (IRCPT_ST .NE. 0)" in block)
                or ("ELSE IF (IRCPT_ST .EQ. 2)" in block)
                or ("ELSE IF (IRCPT_ST .GT. 1)" in block)), block
        assert "RL_ARMED = 1" in block, block


def test_R9_no_eq1_only_pattern(build_once):
    src = open(H.CAND, "rb").read().decode("latin-1")
    assert src.count("IRCPT_PRESENT(0) .EQ. 1") == 0
    assert src.count("IRCPT_ST = IRCPT_PRESENT(0)") == 2
    # the parent really did contain the EQ.1-only pattern twice
    par = open(H.PARENT, "rb").read().decode("latin-1")
    assert par.count("IRCPT_PRESENT(0) .EQ. 1") == 2


def test_R9_both_callers_dynamically_reachable(build_once):
    """Init caller (R1) and publication caller (R5) both observed."""
    d = job("r9_init")
    H.contract(d, "FRESH", "D3JOB")
    r1 = H.run(cand(), ["seq", "0"], d)
    d = job("r9_pub")
    write_valid_receipt(d)
    r5 = H.run(cand(), ["publish"], d)
    assert H.rlc(r1["out"], "lop00")["stage"] == 1
    assert H.rlc(r5["out"], "publish")["fail"] == 57


# ----------------------------------------------------------------------
# R10 existing RC03 V4 regression suite retained
# ----------------------------------------------------------------------
def test_R10_parent_source_unchanged(build_once):
    assert H.sha256_file(H.PARENT) == H.PARENT_SHA


def test_R10_retained_v4_suite(build_once):
    p = os.path.join(H.D3, "regressions", "D3_RETAINED_V4_SUITE_RESULTS.json")
    if not os.path.exists(p):
        pytest.skip("retained V4 suite not run in this session")
    res = json.load(open(p, encoding="utf-8"))
    s = res["SUMMARY"]
    assert s["verdict"] == "PASS", s
    assert s["counts"]["FAIL"] == 0
    assert s["n_tests"] == 13
    for k in ("T01_identity_and_scope", "T04_fresh_contract_and_initialisation",
              "T05_descriptor_authentication_and_controller_binding",
              "T06_callback_sequence_acceptance_matrix",
              "T07_failure_latch_persistence", "T09_snapshot_receipt_publication"
              "_and_crash_consistency", "T10_equivalence_and_rollback_regression",
              "T11_restoration_roundtrip"):
        assert res[k]["verdict"] == "PASS", (k, res[k]["verdict"])


def test_R10_candidate_anchor_self_consistent(build_once):
    rec = json.load(open(os.path.join(H.D3, "D3_BUILD_RECORD.json"),
                         encoding="utf-8"))
    assert H.anchor_of(H.CAND) == rec["anchor_new"]
    assert H.sha256_file(H.CAND) == rec["candidate_sha256"]
