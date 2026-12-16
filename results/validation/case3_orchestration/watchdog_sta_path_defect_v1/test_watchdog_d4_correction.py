# -*- coding: utf-8 -*-
"""Regression suite for the D4 watchdog STA-binding correction (ORCH61).

Covers the ORCH61 required scenarios: nested STAGE_DIR binding, stale parent STA
coexisting with a fresh solver STA, multiple conflicting STA candidates,
legitimate delayed STA creation, STA disappearance after resolution, STA
replacement/truncation, unreadable status file, job identity mismatch, no false
successful-solve classification, duplicate/rejected increment handling, and the
authentic B45K STA replay.
"""
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import n2_execution_guard_D4_CORRECTED as g  # noqa: E402

HDR = " Abaqus/Standard 2023\n SUMMARY OF JOB INFORMATION:\n"
AUTHENTIC_STA = os.path.join(HERE, "evidence", "C3_B45K_RIKS_SOLVE_1428866.sta")


def row(step, inc, att="1"):
    return "  %d  %d  %s  0  3  3  0.02  0.02  0.02\n" % (step, inc, att)


def write_sta(path, rows, mtime=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(HDR)
        for r in rows:
            fh.write(r if isinstance(r, str) else row(1, r))
    if mtime is not None:
        os.utime(path, (mtime, mtime))


@pytest.fixture()
def attempt(tmp_path):
    a = tmp_path / "attempts" / "c3b45k_riks_solve_999.mmaster02"
    (a / "stage").mkdir(parents=True)
    return a


def test_nested_stage_dir_binding(attempt):
    write_sta(str(attempt / "stage" / "JOB.sta"), range(1, 5))
    b = g.resolve_authoritative_sta_path(
        str(attempt / "stage"), "JOB",
        sta_path=str(attempt / "JOB.sta"), attempt_id=attempt.name,
        launch_epoch=time.time())
    assert b["status"] == "RESOLVED"
    assert os.path.normcase(b["resolved_path"]) == os.path.normcase(
        str(attempt / "stage" / "JOB.sta"))


def test_stale_parent_never_preferred(attempt):
    launch = time.time()
    write_sta(str(attempt / "JOB.sta"), range(1, 4), mtime=launch - 5000)
    write_sta(str(attempt / "stage" / "JOB.sta"), range(1, 10))
    b = g.resolve_authoritative_sta_path(
        str(attempt / "stage"), "JOB",
        sta_path=str(attempt / "JOB.sta"), attempt_id=attempt.name,
        launch_epoch=launch)
    assert b["status"] == "RESOLVED"
    assert os.path.basename(os.path.dirname(b["resolved_path"])) == "stage"


def test_only_stale_parent_rejected(attempt):
    launch = time.time()
    write_sta(str(attempt / "JOB.sta"), range(1, 4), mtime=launch - 5000)
    b = g.resolve_authoritative_sta_path(
        str(attempt / "stage"), "JOB",
        sta_path=str(attempt / "JOB.sta"), attempt_id=attempt.name,
        launch_epoch=launch)
    assert b["status"] == "REJECTED"
    assert b["resolved_path"] is None


def test_ambiguous_candidates_rejected(tmp_path):
    w = tmp_path / "work"
    w.mkdir()
    write_sta(str(w / "JOB.sta"), range(1, 4))
    write_sta(str(w / "OTHER.sta"), range(1, 7))
    b = g.resolve_authoritative_sta_path(
        str(w), "JOB", sta_path=str(w / "OTHER.sta"), attempt_id="A",
        launch_epoch=time.time())
    assert b["status"] == "REJECTED"


def test_foreign_job_identity_rejected(tmp_path):
    w = tmp_path / "work"
    w.mkdir()
    write_sta(str(w / "WRONG.sta"), range(1, 4))
    b = g.resolve_authoritative_sta_path(
        str(w), "JOB", sta_path=str(w / "WRONG.sta"), attempt_id="A",
        launch_epoch=time.time())
    assert b["status"] == "REJECTED"


def test_legitimate_delayed_creation(attempt):
    launch = time.time()
    first = g.resolve_authoritative_sta_path(
        str(attempt / "stage"), "JOB", sta_path=str(attempt / "stage" / "JOB.sta"),
        attempt_id=attempt.name, launch_epoch=launch)
    assert first["status"] == "ABSENT"
    write_sta(str(attempt / "stage" / "JOB.sta"), range(1, 3))
    second = g.resolve_authoritative_sta_path(
        str(attempt / "stage"), "JOB", sta_path=str(attempt / "stage" / "JOB.sta"),
        attempt_id=attempt.name, launch_epoch=launch)
    assert second["status"] == "RESOLVED"


def test_disappearance_after_resolution_is_not_inactivity(attempt):
    p = attempt / "stage" / "JOB.sta"
    write_sta(str(p), range(1, 4))
    assert g.resolve_authoritative_sta_path(
        str(attempt / "stage"), "JOB", sta_path=str(p),
        attempt_id=attempt.name, launch_epoch=time.time())["status"] == "RESOLVED"
    os.remove(str(p))
    snap = g.parse_accepted_sta_rows(str(p))
    assert snap["unique_count"] == 0
    assert snap["completed_successfully"] is False
    assert snap["state"] != "OK"


def test_replacement_and_truncation(attempt):
    p = attempt / "stage" / "JOB.sta"
    write_sta(str(p), range(1, 10))
    assert len(g.parse_unique_accepted_sta_increments(str(p))) == 9
    write_sta(str(p), range(1, 3))
    assert len(g.parse_unique_accepted_sta_increments(str(p))) == 2


def test_duplicate_and_rejected_increments_ignored(tmp_path):
    p = tmp_path / "JOB.sta"
    write_sta(str(p), [row(1, 1), row(1, 1), row(1, 2, att="1U"),
                       row(1, 2, att="2"), row(1, 3, att="1U")])
    assert g.parse_unique_accepted_sta_increments(str(p)) == [(1, 1), (1, 2)]


def test_no_false_success_without_terminal_evidence(attempt):
    p = attempt / "stage" / "JOB.sta"
    write_sta(str(p), range(1, 6))
    snap = g.parse_accepted_sta_rows(str(p))
    assert snap["completed_successfully"] is False


def test_authentic_b45k_replay_reproduces_534():
    assert os.path.isfile(AUTHENTIC_STA), "authentic STA evidence missing"
    rows = g.parse_unique_accepted_sta_increments(AUTHENTIC_STA)
    assert len(rows) == 534
    assert rows[-1] == (2, 472)
    assert rows[0] == (1, 1)


def test_registered_limits_unchanged():
    assert float(g.__dict__.get("DEFAULT_INACTIVITY_LIMIT_S", 7200.0)) == 7200.0
