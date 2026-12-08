# -*- coding: utf-8 -*-
"""Smoke import verification for isolated Package 304 (Stage K)."""

import os
import sys

PKG304_DIR = os.path.dirname(os.path.abspath(__file__))
if PKG304_DIR not in sys.path:
    sys.path.insert(0, PKG304_DIR)

import case3_uel_v3_r2 as pkg304


def main():
    assert os.path.isfile(pkg304.UEL_V3_R2_PATH), "Missing f42_mixed_uel_v3_r2.for"
    assert os.path.isfile(pkg304.CRITERIA_PATH), "Missing PROSPECTIVE_ACCEPTANCE_CRITERIA.json"
    print("PKG304_SMOKE_IMPORT_PASS")
    print("UEL_V3_R2_SHA256:", pkg304.compute_sha256(pkg304.UEL_V3_R2_PATH))
    print("FROZEN_UEL_SHA256:", pkg304.FROZEN_UEL_SHA256)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
