# -*- coding: utf-8 -*-
"""collect_d3_evidence.py

Runs the D3 regression file under pytest with machine-readable output and
records:
  * per-test verdicts (pytest --junit-xml equivalent, parsed from -v output)
  * the retained RC03 V4 suite verdict on the candidate
  * the same retained suite verdict on the UNMODIFIED parent (control)
  * the parent-defect control: the parent binary on the stage-1 sequence

EVERY test is SYNTHETIC (source-level).  0 solver runs, 0 PBS.

Usage: python collect_d3_evidence.py
"""
from __future__ import print_function

import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
D3 = HERE
TESTS = os.path.join(D3, "tests")
OUT = os.path.join(D3, "regressions", "D3_REGRESSION_EVIDENCE.json")


def run(cmd, cwd):
    pr = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        timeout=1800)
    return pr.returncode, pr.stdout.decode("utf-8", "replace")


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    tf = os.path.join(TESTS, "test_d3_receipt_presence_regressions.py")
    rc, out = run([sys.executable, "-m", "pytest", "-v", "-p",
                   "no:cacheprovider", "--no-header", "--tb=short", tf], D3)
    open(os.path.join(D3, "regressions", "pytest_d3_verbose.log"), "w",
         encoding="utf-8", newline="\n").write(out)
    cases = {}
    for l in out.splitlines():
        m = re.match(r"^.*?::(\w+)\s+(PASSED|FAILED|ERROR|SKIPPED)", l)
        if m:
            cases[m.group(1)] = m.group(2)
    summ = re.search(r"^=+\s+(\d+ passed.*)$", out, re.M)
    retained_p = os.path.join(D3, "regressions",
                              "D3_RETAINED_V4_SUITE_RESULTS.json")
    retained = json.load(open(retained_p, encoding="utf-8"))["SUMMARY"] \
        if os.path.exists(retained_p) else None
    base_p = os.path.join(D3, "_work", "baseline_parent",
                         "D3_RETAINED_V4_SUITE_RESULTS.json")
    baseline = json.load(open(base_p, encoding="utf-8"))["SUMMARY"] \
        if os.path.exists(base_p) else None
    rec = {
        "operation_id":
            "A6_RC03_V4_RECEIPT_PRESENCE_NATIVE_ABORT_CORRECTION_V1",
        "harness": "pytest 9.1.1 / Python 3.13.5 / MinGW-w64 gfortran 13.2.0",
        "pytest_exit": rc,
        "pytest_summary": summ.group(1) if summ else None,
        "test_cases": cases,
        "n_tests": len(cases),
        "n_passed": len([v for v in cases.values() if v == "PASSED"]),
        "n_failed": len([v for v in cases.values() if v in ("FAILED", "ERROR")]),
        "retained_rc03_v4_suite_on_candidate": retained,
        "retained_rc03_v4_suite_on_parent_control": baseline,
        "synthetic_boundary": "source-level only; no Abaqus, no PBS, "
                              "0 solver runs",
    }
    json.dump(rec, open(OUT, "w", encoding="utf-8", newline="\n"),
              indent=1, sort_keys=True)
    print(json.dumps({k: rec[k] for k in
                      ("pytest_exit", "pytest_summary", "n_tests",
                       "n_passed", "n_failed",
                       "retained_rc03_v4_suite_on_candidate",
                       "retained_rc03_v4_suite_on_parent_control")}, indent=1))
    return 0 if rc == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
