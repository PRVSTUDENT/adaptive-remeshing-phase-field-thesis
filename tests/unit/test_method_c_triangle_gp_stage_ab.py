#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Stage A synthetic unit tests (T1-T6) and Stage B offline checks for candidate
fail-closed isoparametric GP transfer vs legacy c3_orch.transfer_gp_history.

Zero HPC submissions, zero UEL/shared-engine/orchestrator edits.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.validation.verify_method_c_triangle_gp_stage_ab import (  # noqa: E402
    COMMITTED_FROZEN_UEL_171_R12_PATH,
    COMMITTED_FROZEN_UEL_CASE3_PATH,
    FROZEN_UEL_290_SHA,
    FROZEN_UEL_ROOT_SHA,
    OPTIONAL_LOCAL_UEL_290_PATH,
    PKG171_R12_INC_SHA,
    run_candidate_isoparametric_gp_transfer,
    run_stage_a_synthetic_checks,
    sha256_file,
    verify_case125_isolation,
    verify_package171_r12_bitwise,
)


def test_stage_a_t1_to_t6_synthetic_suite() -> None:
    res = run_stage_a_synthetic_checks()
    for key in (
        "T1_tri_to_quad",
        "T2_quad_to_tri",
        "T3_tri_to_tri",
        "T4_slit_flank_separation",
        "T5_missing_and_out_of_domain_fail_closed",
        "T6_frozen_physics_and_bounds",
    ):
        assert res[key]["passed"] is True, f"Stage A check {key} failed: {res[key]}"


def test_stage_a_t5_missing_tri_key_fails_closed_for_both_quad_and_tri_receivers() -> None:
    donor_mesh = {
        "nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (0.0, 2.0)},
        "quads": {},
        "tris": {1: [1, 2, 3]},
    }
    recv_quad = {
        "nodes": {1: (0.1, 0.1), 2: (0.6, 0.1), 3: (0.6, 0.6), 4: (0.1, 0.6)},
        "quads": {10: [1, 2, 3, 4]},
        "tris": {},
    }
    recv_tri = {
        "nodes": {1: (0.1, 0.1), 2: (0.9, 0.1), 3: (0.1, 0.9)},
        "quads": {},
        "tris": {20: [1, 2, 3]},
    }
    with pytest.raises(KeyError, match="Incomplete or invalid donor GP history"):
        run_candidate_isoparametric_gp_transfer(donor_mesh, {}, recv_quad, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    with pytest.raises(KeyError, match="Incomplete or invalid donor GP history"):
        run_candidate_isoparametric_gp_transfer(donor_mesh, {}, recv_tri, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)


def test_stage_a_t5_large_out_of_domain_quad_fails_closed() -> None:
    donor_mesh = {
        "nodes": {1: (0.0, 70.0), 2: (1.0, 70.0), 3: (1.0, 71.0), 4: (0.0, 71.0)},
        "quads": {1: [1, 2, 3, 4]},
        "tris": {},
    }
    recv_far_quad = {
        "nodes": {1: (1.5, 70.1), 2: (1.6, 70.1), 3: (1.6, 70.9), 4: (1.5, 70.9)},
        "quads": {10: [1, 2, 3, 4]},
        "tris": {},
    }
    with pytest.raises(ValueError, match="Unresolved host element"):
        run_candidate_isoparametric_gp_transfer(
            donor_mesh,
            {(1, 1): 1.0, (1, 2): 1.0, (1, 3): 1.0, (1, 4): 1.0},
            recv_far_quad,
            slit_y=70.0,
            slit_a0=0.5,
            bin_size=0.5,
        )


def test_stage_b_package171_r12_bitwise_identity() -> None:
    pkg = verify_package171_r12_bitwise()
    assert pkg["c5_donor_elements"] == 12996
    assert pkg["c6_receiver_elements"] == 15252
    assert pkg["triangle_elements_count"] == 0
    assert pkg["bitwise_identical"] is True
    assert pkg["in_memory_rebuilt_inc_sha256"] == PKG171_R12_INC_SHA
    assert pkg["package_uel_sha256"] == FROZEN_UEL_290_SHA


def test_stage_b_case125_isolation_and_frozen_uels() -> None:
    iso = verify_case125_isolation()
    assert iso["all_isolated"] is True
    for row in iso["orchestrators"]:
        assert row["sha_match"] is True
        assert row["transfer_gp_history_occurrences"] == 0
        assert row["isoparametric_gp_transfer_occurrences"] == 0
        assert row["defines_transfer_state_fields"] is True
        assert row["uses_compute_tri_gp_coords"] is True

    assert sha256_file(COMMITTED_FROZEN_UEL_CASE3_PATH) == FROZEN_UEL_290_SHA
    assert sha256_file(COMMITTED_FROZEN_UEL_171_R12_PATH) == FROZEN_UEL_290_SHA
    assert sha256_file(REPO_ROOT / "models" / "pandey_kumar_mode1" / "f42_mixed_uel.for") == FROZEN_UEL_ROOT_SHA
    if OPTIONAL_LOCAL_UEL_290_PATH.is_file():
        assert sha256_file(OPTIONAL_LOCAL_UEL_290_PATH) == FROZEN_UEL_290_SHA
