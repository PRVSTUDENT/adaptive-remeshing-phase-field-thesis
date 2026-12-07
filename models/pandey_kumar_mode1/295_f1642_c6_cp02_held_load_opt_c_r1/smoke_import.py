#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Non-solving offline/remote preflight smoke test for F1642 (295, Option C) PDAS driver:
- Imports package-local remediated driver_f1642_cp02_c6_opt_c_coupled_pdas.py
- Verifies zero reliance on untracked c4_to_c5_spatial_mapping.py
- Executes driver.load() on the package directory
- Asserts 15,252 elements, 15,559 nodes, 61,008 GP histories, CP02 held uy,
  Node 7685 Option C symmetric mean, and 3-layer UMATELEM SDV deck synthesis.
"""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
cur_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(cur_dir))
if (cur_dir / "runtime").is_dir():
    sys.path.insert(0, str(cur_dir / "runtime"))
if len(cur_dir.parents) >= 3 and (cur_dir.parents[2] / "scripts").is_dir():
    sys.path.insert(0, str(cur_dir.parents[2]))

import driver_f1642_cp02_c6_opt_c_coupled_pdas as f1642_drv

driver = f1642_drv.Package171R12C6PDASDriver(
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
assert abs(driver.u0[7685][0] - (-4.38101052420484768e-04)) <= 1.0e-15
assert abs(driver.u0[7685][1] - (9.66028052541763869e-04)) <= 1.0e-15
assert abs(driver.d0[7685] - (6.46292010817394180e-01)) <= 1.0e-15
assert abs(f1642_drv.DONOR_REFERENCE_FORCE_KN - 0.17944329015383154) <= 1.0e-12
assert abs(f1642_drv.DONOR_REFERENCE_TOTAL_ENERGY_KNMM - 0.0002255006134401627) <= 1.0e-12
assert "c4_to_c5_spatial_mapping" not in sys.modules
mech_txt = driver._deck(1, "mechanical", driver.d0, set(), driver.u0, driver.h0, driver.target_uy)
phase_txt = driver._deck(1, "phase", driver.d0, {1}, driver.u0, driver.h0, driver.target_uy)
assert "*Element, type=CPE4, elset=UMATELEM" in mech_txt and "*Element, type=CPE4, elset=UMATELEM" in phase_txt
assert "*Element Output, elset=UMATELEM\nSDV\n" in mech_txt and "*Element Output, elset=UMATELEM\nSDV\n" in phase_txt
print("F1642_SMOKE_IMPORT_PASS")
