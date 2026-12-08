# -*- coding: utf-8 -*-
"""Offline unit and verification tests for Package 304 (Stage K0)."""

import csv
import json
import os
import sys

import numpy as np
import pytest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PKG304_DIR = os.path.join(REPO_ROOT, "models", "pandey_kumar_mode1", "304_method_c_case3_uel_v3_r2")
if PKG304_DIR not in sys.path:
    sys.path.insert(0, PKG304_DIR)

import case3_uel_v3_r2 as pkg304


def test_v303_units_02_and_protected_hashes():
    assert "1.0 J" in pkg304.PHYSICAL_UNITS["total_energy_at_t1mm"]
    assert "1000 mJ" in pkg304.PHYSICAL_UNITS["total_energy_at_t1mm"]
    assert "J/mm" in pkg304.PHYSICAL_UNITS["energy_per_unit_thickness"]
    crit = json.load(open(pkg304.CRITERIA_PATH, encoding="utf-8"))
    assert crit["schema"] == "METHOD_C_CASE3_PACKAGE304_PROSPECTIVE_CRITERIA_V1"
    assert "1.0 J" in crit["dimensional_convention_v303_units_02"]["total_integrated_energy_at_t1mm"]
    assert pkg304.compute_sha256(
        os.path.join(REPO_ROOT, "models/pandey_kumar_mode1/290_method_c_case3/f42_mixed_uel.for")
    ) == "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"
    assert pkg304.compute_sha256(
        os.path.join(REPO_ROOT, "models/pandey_kumar_mode1/303_method_c_case3_uel_v3_r1/f42_mixed_uel_v3.for")
    ) == "D594E41B565FE189D196FF1B11BB6B58961A652EF43AB46B20133586C7B18018"


def test_v303_scale_01_topology_validation_positive_and_negative():
    # Sharp slit coincident nodes 2 and 10 at (1.0, 0.0) plus non-phase RP node 999999
    nodes = {
        1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0),
        10: (1.0, 0.0), 11: (2.0, 0.0), 12: (2.0, 1.0),
        999999: (1.0, 2.0),
    }
    quads = {1: (1, 2, 3, 4)}
    tris = {2: (10, 11, 12)}
    u5_entries = pkg304.build_u5_node_mapping({**quads, **tris}, nodes, u5_offset=6)
    res = pkg304.validate_full_scale_v3_r2_topology(nodes, quads, tris, u5_offset=6, u5_entries=u5_entries)
    assert res["topology_valid"] is True
    assert res["n_u5_nodes"] == 7
    assert res["n_non_phase_nodes_excluded"] == 1
    assert res["coincident_coordinate_groups"] == 1

    # Negative: inverted triangle Jacobian must raise
    bad_tris = {2: (10, 12, 11)}
    with pytest.raises(ValueError, match="Non-positive Jacobian"):
        pkg304.validate_full_scale_v3_r2_topology(nodes, quads, bad_tris, u5_offset=6, u5_entries=u5_entries)

    # Negative: overlapping Q4 and T3 EID must raise
    with pytest.raises(ValueError, match="Overlapping"):
        pkg304.validate_full_scale_v3_r2_topology(nodes, quads, {1: (10, 11, 12)}, u5_offset=6, u5_entries=u5_entries)


def test_v303_rollback_audit_01_lossless_snapshot_verification(tmp_path):
    csv_p = tmp_path / "uel_rollback_snapshots.csv"
    with open(csv_p, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Event", "Step", "Increment", "Attempt", "Rollback", "Kind", "Idx1", "Idx2",
                    "Val1", "Val2", "Val3", "Val4", "Val5", "Val6"])
        # LOP2_COMMIT at (1,1)
        w.writerow(["LOP2_COMMIT", 1, 1, 1, 0, "NODE", 1, 1, 0.4, 0.4, 0.4, 1.0, -0.01, -0.01])
        w.writerow(["LOP2_COMMIT", 1, 1, 1, 0, "GP", 1, 1, 0.05, 0.05, 0.4, 0.4, 0.0, 0.0])
        # Cutback at (2,1): trial spiked to d=0.95, H=5.0
        w.writerow(["LOP1_BEFORE_RESTORE", 2, 1, 2, 1, "NODE", 1, 1, 0.95, 0.4, 0.4, 1.0, 0.02, -0.01])
        w.writerow(["LOP1_BEFORE_RESTORE", 2, 1, 2, 1, "GP", 1, 1, 5.0, 0.05, 0.95, 0.4, 0.0, 0.0])
        # Exact lossless restoration
        w.writerow(["LOP1_AFTER_RESTORE", 2, 1, 2, 1, "NODE", 1, 1, 0.4, 0.4, 0.4, 1.0, -0.01, -0.01])
        w.writerow(["LOP1_AFTER_RESTORE", 2, 1, 2, 1, "GP", 1, 1, 0.05, 0.05, 0.4, 0.4, 0.0, 0.0])

    evs = pkg304.parse_rollback_snapshots_csv(str(csv_p))
    pairs = pkg304.verify_array_level_rollback_snapshots(evs, expected_n_nodes=1, expected_n_gps=1, sta_rejected_keys={(2, 1)})
    assert len(pairs) == 1
    p = pairs[0]
    assert p["exact_hash_match"] is True
    assert p["rejected_excursion_max_h"] == pytest.approx(4.95)
    assert p["restoration_err_max_d"] == 0.0
    assert p["restoration_err_max_h"] == 0.0
    assert p["restoration_err_max_lam"] == 0.0
    assert p["restoration_err_max_lb"] == 0.0


def test_write_pkg304_probe_deck_13_props(tmp_path):
    nodes = {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (2.0, 1.0), 4: (0.0, 1.0)}
    quads = {1: (1, 2, 3, 4)}
    tris = {}
    props = (0.5, 0.0027, 210.0, 0.3, 1.0e-7)
    h_init = {(1, g): 0.0 for g in range(1, 5)}
    inp = tmp_path / "k1.inp"
    meta = pkg304.write_small_uel_v3_r2_probe_deck(
        str(inp), nodes, quads, tris, props, h_init,
        step_lines=["*STEP\n*STATIC\n1.0, 1.0\n*END STEP"],
        lb_vec=np.array([0.4, 0.35, 0.05, 0.4]),
        ub_vec=np.ones(4),
        pen_c=1.0,
        commit_stat_tol=1.0e-7,
        commit_feas_tol=1.0e-9,
        snapshot_flag=1,
    )
    txt = inp.read_text(encoding="utf-8")
    assert "TYPE=U5, PROPERTIES=13" in txt
    assert meta["topology"]["topology_valid"] is True
    assert meta["topology"]["n_u5_nodes"] == 4
