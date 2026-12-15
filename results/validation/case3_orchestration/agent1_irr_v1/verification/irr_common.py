# -*- coding: utf-8 -*-
"""Shared helpers for AGENT_1 IRR V1 (METHOD_C_SHARED_OPERATIVE_IRREVERSIBILITY_
EXPERIMENTAL_CLOSURE_V1).  Offline only.

Reuses the frozen V5 generalized transfer / projection / certification core
READ-ONLY (results/validation/case3_orchestration/agent1_c07_v5/verification)
and the V3 mesh parser READ-ONLY.  No V5/V4/V3 artifact is written here.
"""

import hashlib
import json
import os
import sys
from collections import OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
IRRDIR = os.path.normpath(os.path.join(HERE, ".."))
REPO = os.path.normpath(os.path.join(HERE, "..", "..", "..", "..", ".."))
V5VER = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07_v5", "verification")
V5DIR = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07_v5")
V3VER = os.path.join(REPO, "results", "validation", "case3_orchestration", "agent1_c07", "verification")
for _p in (V5VER, V3VER):
    if _p not in sys.path:
        sys.path.insert(0, _p)

PREP = os.path.join(REPO, "models", "pandey_kumar_mode1", "325_c22_restart_investigation", "prospective_prep")
DECK_C06 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE6.inp")
DECK_C07 = os.path.join(PREP, "PK_METHOD_C_CASE3_CYCLE7.inp")
DONOR_STATE = os.environ.get("C06_DONOR_STATE", r"C:\Users\pruth\AppData\Local\Temp\commandcode"
                             r"\D--Master-thesis-Adaptive-remeshing"
                             r"\4fd1eb51-a603-4be2-b0a2-6ab409f37b4b\scratchpad\C06_terminal_state.json")

FROZEN_UEL = os.path.join(PREP, "f42_mixed_uel.for")
RC03_V4 = os.path.join(REPO, "models", "pandey_kumar_mode1", "329_agent6_c00_pipeline",
                       "restart_variant_rc03_v4", "f42_mixed_uel_restart_aware_rc03_v4.for")
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
RC03_V4_SHA = "92D1A3EC43C2054C650816B418FD6542B8DC6A2A74B3638E29D5AF45CBE2F34F"

TOL = 1.0e-7                     # registered irreversibility tolerance (unchanged)
L0 = 0.2850
GC = 0.002280
SLIT_Y = 70.0
SLIT_A0 = 10.0


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().upper()


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest().upper()


def dump_json(path, obj):
    def _conv(o):
        try:
            import numpy as _np
        except Exception:
            _np = None
        if _np is not None:
            if isinstance(o, _np.integer):
                return int(o)
            if isinstance(o, _np.floating):
                return float(o)
            if isinstance(o, _np.bool_):
                return bool(o)
            if isinstance(o, _np.ndarray):
                return o.tolist()
        if isinstance(o, OrderedDict):
            return dict(o)
        raise TypeError("not JSON serializable: %r" % (type(o),))

    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(obj, fh, indent=2, default=_conv)
        fh.write("\n")
    return sha256(path)


def rp(path):
    try:
        return os.path.relpath(path, REPO).replace("\\", "/")
    except Exception:
        return path


def pin(path, expected=None):
    """Hash an artifact and (optionally) assert equality with an expected digest."""
    if not os.path.isfile(path):
        return {"path": rp(path), "sha256": None, "exists": False, "expected": expected,
                "match": False}
    h = sha256(path)
    return {"path": rp(path), "sha256": h, "exists": True, "expected": expected,
            "match": (h == expected) if expected else None}
