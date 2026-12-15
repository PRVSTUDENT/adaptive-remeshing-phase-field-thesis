# -*- coding: utf-8 -*-
"""run_t43_matrix_replay_v1.py

Replays the PREVIOUS (ORCH43 / V1) offline T43 matrix unchanged and writes
its result to a NEW file, so that the historical record
A6_OFFLINE_TEST_RESULTS_V1.json is preserved byte-for-byte.

Purpose: prove that the existing harness and the existing C1364CE1 test
suite still pass with the same toolchain after the RC-03 work, i.e. that
the V3 suite is a superset and not a replacement.

Usage:  python run_t43_matrix_replay_v1.py
Output: ../A6_OFFLINE_TEST_RESULTS_V1_REPLAY.json
"""
from __future__ import print_function

import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.abspath(os.path.join(HERE, ".."))
OUT = os.path.join(PKG, "A6_OFFLINE_TEST_RESULTS_V1_REPLAY.json")

spec = importlib.util.spec_from_file_location(
    "t43", os.path.join(HERE, "run_t43_matrix.py"))
t43 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(t43)


def write_results(results):
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(results, fh, indent=2)
        fh.write("\n")
    print("wrote", OUT)


t43.write_results = write_results
t43.main()
