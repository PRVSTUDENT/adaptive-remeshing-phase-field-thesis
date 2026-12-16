# -*- coding: utf-8 -*-
"""run_retained_v4_suite_on_candidate.py

Runs the RETAINED, UNMODIFIED RC03 V4 offline regression matrix
(models/.../329_agent6_c00_pipeline/offline_tests/run_c07_rc03_matrix_v4.py)
with exactly ONE substitution: the candidate source under test.

The retained module is imported, never edited.  Only two things of the
imported copy are redirected:

  V4_FOR        -> the corrected RC03 V4 descendant under test
  write_results -> a thin wrapper that writes the results JSON into this
                   deliverable directory instead of overwriting the
                   retained A6_V4/A6_OFFLINE_TEST_RESULTS_V4_RC03.json

Everything else (driver, stubs, V3 predecessor, V1 predecessor, gate
candidate, frozen production UEL, every test body and threshold) is the
retained code, executed unchanged.

Usage:
  python run_retained_v4_suite_on_candidate.py <candidate.for> <outdir>
"""
from __future__ import print_function

import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "..", ".."))
RETAINED = os.path.join(
    REPO, "models", "pandey_kumar_mode1", "329_agent6_c00_pipeline",
    "offline_tests", "run_c07_rc03_matrix_v4.py")


def load_retained():
    spec = importlib.util.spec_from_file_location("retained_v4_matrix", RETAINED)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    if len(sys.argv) < 3:
        print("usage: run_retained_v4_suite_on_candidate.py <candidate.for> <outdir>")
        return 2
    cand = os.path.abspath(sys.argv[1])
    outdir = os.path.abspath(sys.argv[2])
    if not os.path.isfile(cand):
        print("candidate not found:", cand)
        return 2
    if not os.path.isdir(outdir):
        os.makedirs(outdir)
    m = load_retained()
    sys.path.insert(0, os.path.dirname(RETAINED))
    m.V4_FOR = cand
    final = os.path.join(outdir, "D3_RETAINED_V4_SUITE_RESULTS.json")
    orig = m.write_results

    def redirect(R_, _path):
        return orig(R_, final)

    m.write_results = redirect
    print("retained matrix:", RETAINED)
    print("candidate      :", cand)
    m.main()
    if not os.path.isfile(final):
        print("NO RESULTS WRITTEN")
        return 3
    counts = json.load(open(final, encoding="utf-8"))["SUMMARY"]
    print("retained suite summary:", json.dumps(counts, sort_keys=True))
    print("results        :", final)
    return 0


if __name__ == "__main__":
    sys.exit(main())
