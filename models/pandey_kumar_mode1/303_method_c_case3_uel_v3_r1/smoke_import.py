# -*- coding: utf-8 -*-
"""Smoke import verification for isolated Package 303 (Stage J)."""

import os
import sys

PKG303_DIR = os.path.dirname(os.path.abspath(__file__))
if PKG303_DIR not in sys.path:
    sys.path.insert(0, PKG303_DIR)

import case3_uel_v3_r1 as pkg303


def main():
    assert os.path.isfile(pkg303.UEL_V3_PATH), "Missing f42_mixed_uel_v3.for"
    assert os.path.isfile(pkg303.CRITERIA_PATH), "Missing PROSPECTIVE_ACCEPTANCE_CRITERIA.json"
    print("PKG303_SMOKE_IMPORT_PASS")
    print("UEL_V3_SHA256:", pkg303.compute_sha256(pkg303.UEL_V3_PATH))
    print("FROZEN_UEL_SHA256:", pkg303.FROZEN_UEL_SHA256)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
