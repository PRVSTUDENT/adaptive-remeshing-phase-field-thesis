#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Offline smoke check for isolated Stage C C48->C49 package (zero solver calls)."""

import hashlib
import importlib.util
import sys
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent
REPO_ROOT = PKG_DIR.parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

EXPECTED_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
EXPECTED_SHARED_ISO_SHA = "6B421EB1892D3F62DCF1A579304BBB574F0A5977283F61D8C5C0A6FC8BB9F0A1"

def sha256_file(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()

def main() -> int:
    assert sha256_file(PKG_DIR / "f42_mixed_uel.for") == EXPECTED_UEL_SHA
    iso_path = REPO_ROOT / "scripts/state_transfer/isoparametric_gp_transfer.py"
    assert sha256_file(iso_path) == EXPECTED_SHARED_ISO_SHA
    orch_path = PKG_DIR / "case3_stage_c_orchestrator_patched.py"
    spec = importlib.util.spec_from_file_location("stage_c_orch_smoke", str(orch_path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # T1 quick check: 1-GP donor tri -> receiver quad (must recover 12.5, not 12.5/3)
    d_m = {"nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (0.0, 2.0)}, "quads": {}, "tris": {1: [1, 2, 3]}}
    r_m = {"nodes": {1: (0.1, 0.1), 2: (0.6, 0.1), 3: (0.6, 0.6), 4: (0.1, 0.6)}, "quads": {10: [1, 2, 3, 4]}, "tris": {}}
    out = mod.transfer_gp_history(d_m, {(1, 1): 12.5}, r_m, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    assert max(abs(out[(10, g)] - 12.5) for g in range(1, 5)) <= 1e-14

    # T5 quick fail-closed check: missing donor tri key raises KeyError
    raised = False
    try:
        mod.transfer_gp_history(d_m, {}, r_m, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    except KeyError:
        raised = True
    assert raised
    print("STAGE_C_C48_C49_SMOKE_IMPORT_PASS")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
