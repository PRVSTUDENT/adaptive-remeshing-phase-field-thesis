#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Non-solving offline/remote preflight smoke test for F1640 (294) PDAS driver:
- Imports package-local remediated driver_f1640_cp02_c6_coupled_pdas.py
- Verifies zero reliance on untracked c4_to_c5_spatial_mapping.py
- Executes driver.load() on the package directory
- Asserts 15,252 elements, 15,559 nodes, 61,008 GP histories, and CP02 held uy
"""

import sys
from pathlib import Path

cur_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(cur_dir))
if (cur_dir / "runtime").is_dir():
    sys.path.insert(0, str(cur_dir / "runtime"))
if len(cur_dir.parents) >= 3 and (cur_dir.parents[2] / "scripts").is_dir():
    sys.path.insert(0, str(cur_dir.parents[2]))

import driver_f1640_cp02_c6_coupled_pdas as f1640_drv

driver = f1640_drv.Package171R12C6PDASDriver(
    package=cur_dir,
    output=cur_dir / "smoke_out",
    extractor=cur_dir / "smoke_import.py",
)
driver.load()
assert len(driver.mesh.elements) == 15252, f"Expected 15252 elements, got {len(driver.mesh.elements)}"
assert len(driver.mesh.nodes) == 15559, f"Expected 15559 nodes, got {len(driver.mesh.nodes)}"
assert len(driver.u0) == 15559
assert len(driver.d0) == 15559
assert len(driver.h0) == 61008, f"Expected 61008 GPs, got {len(driver.h0)}"
assert abs(driver.target_uy - 0.0018653125442191958) <= 1.0e-15
assert abs(f1640_drv.DONOR_REFERENCE_FORCE_KN - 0.17944329015383154) <= 1.0e-12
assert abs(f1640_drv.DONOR_REFERENCE_TOTAL_ENERGY_KNMM - 0.0002255006134401627) <= 1.0e-12
assert "c4_to_c5_spatial_mapping" not in sys.modules
print("F1640_SMOKE_IMPORT_PASS")
