#!/usr/bin/env python3
"""Unit tests for offline circular-hole arc snap-back prototype and Case 2 mitigation report."""
from __future__ import annotations

import json
import math
from pathlib import Path
import sys

V1_DIR = Path(__file__).resolve().parents[1]
V2_DIR = V1_DIR.parent / "cross_benchmark_resolution_v2"
REPO_ROOT = V1_DIR.parents[2]
for _p in (str(REPO_ROOT), str(V1_DIR), str(V2_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import audit_p0_c1_donor_v4_six_gates as sixg  # noqa: E402
import donor_space_refiner_v2 as refiner  # noqa: E402
import isolated_hole_snapback_and_mitigation as hsm  # noqa: E402


def test_detect_and_snapback_case2_and_case4_holes_preserve_positive_jacobian() -> None:
    c2_inp = (
        REPO_ROOT
        / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
        / "P1_case2_c00_exp5_r2_donor_v4_entryq/solve/PK_C2_C00_EXP5R2_DONOR_V4.inp"
    )
    c2_raw = sixg.parse_case1_inp_mesh(c2_inp)
    c2_holes = hsm.detect_circular_hole_boundaries(c2_raw["nodes"], c2_raw["quads"], c2_raw["tris"])
    assert len(c2_holes) == 1
    assert abs(c2_holes[0]["cx"] - 0.65) < 1e-5
    assert abs(c2_holes[0]["cy"] - 0.65) < 1e-5
    assert abs(c2_holes[0]["r"] - 0.10) < 1e-5

    c4_inp = (
        REPO_ROOT
        / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
        / "P2_case4_exp5_r2_seven_hole_v4_entryq/solve/PK_C4_EXP5R2_SEVENHOLE_DONOR_V4.inp"
    )
    c4_raw = sixg.parse_case1_inp_mesh(c4_inp)
    c4_holes = hsm.detect_circular_hole_boundaries(c4_raw["nodes"], c4_raw["quads"], c4_raw["tris"])
    assert len(c4_holes) == 7

    c4_rim_nids = set().union(*(c["boundary_nids"] for c in c4_holes))
    c4_rim_eids = {
        eid
        for eid, conn in list(c4_raw["quads"].items()) + list(c4_raw["tris"].items())
        if any(n in c4_rim_nids for n in conn)
    }
    d0 = {n: 0.0 for n in c4_raw["nodes"]}
    u0 = {n: (0.0, 0.0) for n in c4_raw["nodes"]}
    h0 = {
        (eid, k): 0.0
        for eid, conn in list(c4_raw["quads"].items()) + list(c4_raw["tris"].items())
        for k in range(1, (4 if len(conn) == 4 else 1) + 1)
    }
    lv0 = {eid: 0 for eid in list(c4_raw["quads"]) + list(c4_raw["tris"])}
    ref_raw = refiner.refine_donor_space_conforming_2to1(
        c4_raw["nodes"], c4_raw["quads"], c4_raw["tris"],
        c4_rim_eids, d0, u0, d0, h0,
        top_nids=c4_raw["n_top"], bottom_nids=c4_raw["n_bottom"], pin_nids=c4_raw["n_pin"],
        elem_levels=lv0,
    )
    snapped = hsm.apply_arc_snapback_on_ref_out(
        ref_raw, c4_raw["nodes"], c4_raw["quads"], c4_raw["tris"], c4_holes
    )
    assert snapped["snapped_node_count"] == 157
    assert snapped["rejected_jacobian_count"] == 0
    assert snapped["min_q4_jacobian"] > 0.0
    assert snapped["min_t3_area"] > 0.0
    assert all(cc["hole_interior_untouched"] for cc in snapped["circle_checks"])
    # Assert no hole interior nodes slipped inside circle radius minus floating tolerance
    for cc in snapped["circle_checks"]:
        assert cc["min_receiver_node_r"] >= cc["fit_r"] - 1e-6


def test_mitigation_study_report_invariants() -> None:
    rep = json.loads((V1_DIR / "ISOLATED_HOLE_SNAPBACK_AND_MITIGATION_REPORT_20261217.json").read_text(encoding="utf-8"))
    assert rep["live_code_edits"] == 0
    assert rep["new_pbs_submitted"] == 0
    s_on = rep["case2_1429595_snapback_comparison"]["with_snapback"]
    assert s_on["arc_snapback"]["circle_checks"][0]["hole_interior_untouched"] is True
    assert s_on["single_pass"]["d_healing_viol"] == 0
    assert s_on["single_pass"]["h_healing_viol"] == 0
    early0 = rep["mitigation_option_b_earlier_remesh_load_sweep"][0]
    assert early0["donor_u2_mm"] == 0.0055
    assert early0["coupled"]["converged"] is True
    assert early0["coupled"]["max_d"] < 0.70
