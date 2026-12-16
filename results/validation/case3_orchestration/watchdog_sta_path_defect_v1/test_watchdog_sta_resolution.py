# -*- coding: utf-8 -*-
"""Regression tests for the isolated STA-path-resolution watchdog correction.

Covers: nested work directories, missing STA paths, duplicate increments,
rejected increments and genuine inactivity. Offline only; no PBS, no Abaqus.
"""
import json
import os
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import n2_watchdog_sta_resolution_corrected as wd  # noqa: E402


STA_HEADER = " Abaqus/Standard 2023                  DATE 16-Dec-2026 TIME 02:44:30\n SUMMARY OF JOB INFORMATION:\n"


def _row(step, inc, att="1", sev="0", eq="3", tot="3", lpf="0.0200"):
    return "  %d  %d  %s  %s  %s  %s  %s\n" % (step, inc, att, sev, eq, tot, lpf)


def _write_sta(path, rows):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(STA_HEADER)
        for r in rows:
            fh.write(r)


def test_nested_work_directory_resolves_sta_in_stage_dir(tmp_path):
    attempt = tmp_path / "attempts" / "c3b45k_riks_solve_999.mmaster02"
    stage = attempt / "stage"
    stage.mkdir(parents=True)
    _write_sta(str(stage / "JOB.sta"), [_row(1, i) for i in range(1, 6)])

    resolved, checked = wd.resolve_sta_path(
        monitored_sta_path=str(attempt / "JOB.sta"),
        work_dir=str(stage),
        attempt_id="c3b45k_riks_solve_999.mmaster02",
        job_name="JOB",
    )
    assert resolved is not None
    assert os.path.normpath(resolved) == os.path.normpath(str(stage / "JOB.sta"))
    assert len(checked) >= 2


def test_existing_monitored_path_wins_unchanged(tmp_path):
    attempt = tmp_path / "attempts" / "A"
    attempt.mkdir(parents=True)
    _write_sta(str(attempt / "JOB.sta"), [_row(1, 1)])
    resolved, _ = wd.resolve_sta_path(str(attempt / "JOB.sta"), str(attempt / "stage"), job_name="JOB")
    assert os.path.normpath(resolved) == os.path.normpath(str(attempt / "JOB.sta"))


def test_missing_sta_is_its_own_reason_not_inactivity(tmp_path):
    work = tmp_path / "stage"
    work.mkdir()
    log = tmp_path / "out.log"
    rec = wd.monitor_with_resolved_sta_watchdog(
        cmd=[sys.executable, "-c", "import time; time.sleep(10)"],
        work_dir=str(work),
        stdout_log_path=str(log),
        sta_path=str(tmp_path / "absent.sta"),
        inactivity_limit_s=7200.0,
        sta_missing_grace_s=0.5,
        poll_interval_s=0.05,
        job_name="ABSENT",
    )
    assert rec["timed_out_reason"].startswith("WATCHDOG_STA_UNRESOLVED_AFTER_")
    assert "INACTIVITY" not in rec["timed_out_reason"]
    assert rec["unique_accepted_increments_observed"] == 0
    assert rec["resolved_sta_path"] is None
    assert rec["process_tree_terminated"] is True


def test_duplicate_increments_do_not_refresh_timer(tmp_path):
    stage = tmp_path / "stage"
    sta = stage / "JOB.sta"
    _write_sta(str(sta), [_row(1, 1), _row(1, 1), _row(1, 2), _row(1, 2)])
    assert wd.parse_unique_accepted_sta_increments(str(sta)) == [(1, 1), (1, 2)]


def test_rejected_and_u_attempts_ignored(tmp_path):
    sta = tmp_path / "JOB.sta"
    _write_sta(
        str(sta),
        [_row(1, 1), _row(1, 2, att="1U"), _row(1, 2, att="2"), _row(1, 3, att="1U")],
    )
    assert wd.parse_unique_accepted_sta_increments(str(sta)) == [(1, 1), (1, 2)]


def test_genuine_inactivity_still_terminates(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    sta = stage / "JOB.sta"
    _write_sta(str(sta), [_row(1, 1), _row(1, 2)])
    log = tmp_path / "out.log"
    rec = wd.monitor_with_resolved_sta_watchdog(
        cmd=[sys.executable, "-c", "import time; time.sleep(10)"],
        work_dir=str(stage),
        stdout_log_path=str(log),
        sta_path=str(tmp_path / "wrong" / "JOB.sta"),  # defect: wrong path
        inactivity_limit_s=0.5,
        sta_missing_grace_s=60.0,
        poll_interval_s=0.05,
        job_name="JOB",
    )
    # Path is resolved into stage/, increments exist but do not grow -> real inactivity.
    assert rec["resolved_sta_path"] is not None
    assert rec["timed_out_reason"].startswith("UNIQUE_ACCEPTED_INCREMENT_INACTIVITY_EXCEEDED_")
    assert rec["sta_path_defect_detected"] is True
    assert rec["unique_accepted_increments_observed"] == 2


def test_growing_increments_prevent_termination(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    sta = stage / "JOB.sta"
    _write_sta(str(sta), [_row(1, 1)])
    log = tmp_path / "out.log"

    def _writer():
        for i in range(2, 14):
            time.sleep(0.1)
            with open(str(sta), "a", encoding="utf-8", newline="\n") as fh:
                fh.write(_row(1, i))

    import threading

    t = threading.Thread(target=_writer, daemon=True)
    t.start()
    rec = wd.monitor_with_resolved_sta_watchdog(
        cmd=[sys.executable, "-c", "import time; time.sleep(1.5)"],
        work_dir=str(stage),
        stdout_log_path=str(log),
        sta_path=str(tmp_path / "wrong" / "JOB.sta"),
        inactivity_limit_s=0.8,
        sta_missing_grace_s=60.0,
        poll_interval_s=0.05,
        job_name="JOB",
    )
    t.join(timeout=5)
    assert rec["timed_out_reason"] is None
    assert rec["returncode"] == 0
    assert rec["unique_accepted_increments_observed"] >= 10


def test_exec_record_is_written(tmp_path):
    stage = tmp_path / "stage"
    stage.mkdir()
    _write_sta(str(stage / "JOB.sta"), [_row(1, 1), _row(1, 2)])
    out = tmp_path / "exec.json"
    wd.monitor_with_resolved_sta_watchdog(
        cmd=[sys.executable, "-c", "print('ok')"],
        work_dir=str(stage),
        stdout_log_path=str(tmp_path / "o.log"),
        sta_path=str(tmp_path / "wrong" / "JOB.sta"),
        inactivity_limit_s=7200.0,
        exec_record_out=str(out),
        attempt_id="A",
        reservation_id="R",
        job_name="JOB",
    )
    rec = json.loads(out.read_text(encoding="utf-8"))
    assert rec["attempt_id"] == "A"
    assert rec["reservation_id"] == "R"
    assert rec["resolved_sta_path"] is not None
    assert rec["sta_path_defect_detected"] is True
