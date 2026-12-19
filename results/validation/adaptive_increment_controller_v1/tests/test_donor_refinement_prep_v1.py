#!/usr/bin/env python3
"""Offline unit & integrity tests for DONOR_REFINEMENT_VERIFICATION_PREP_V1 (0 HPC)."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import pytest

THIS_DIR = Path(__file__).resolve().parent.parent
ROOT = THIS_DIR.parents[2]
PKG_BASE = ROOT / "models/pandey_kumar_mode1/335_crossbench_exp_v5_packages"
if str(THIS_DIR) not in sys.path:
    sys.path.insert(0, str(THIS_DIR))

import path_ahead_refinement_trigger as pat  # noqa: E402

EXP_V5_R2_UEL_SHA = "3DCE168BB5658DB6D8A2A150DD84772459B91E7FF4ABB806834942FD24CF8E35"
FROZEN_UEL_SHA = "CE8D5EDCD2911DCB018BB15275271F874E7EA62B8FB48CF4A8297469A83ACDD6"


def _make_grid(nx: int, ny: int, h: float):
    nodes = {}
    nid = 1
    idx = {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            nodes[nid] = (i * h, j * h)
            idx[(i, j)] = nid
            nid += 1
    quads = {}
    eid = 1
    for j in range(ny):
        for i in range(nx):
            quads[eid] = [idx[(i, j)], idx[(i + 1, j)], idx[(i + 1, j + 1)], idx[(i, j + 1)]]
            eid += 1
    return nodes, quads, {}, idx


def _sha_low(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().lower()


def test_path_ahead_trigger_fires_on_coarse_ahead():
    # l0 = 0.285 -> limit 0.5*l0 = 0.1425. Grid h = 0.30 (h/l0 = 1.053 > 0.5)
    nodes, quads, tris, _idx = _make_grid(8, 4, h=0.30)
    d_elem = {e: 0.0 for e in quads}
    d_elem[1] = 0.35  # active front element
    res = pat.check_path_ahead_trigger(
        nodes, quads, tris, d_elem,
        l0_mm=0.285, h_over_l0_limit=0.50, d_front=0.20, d_max_intact=0.45, lookahead_l0=3.0,
    )
    assert res["should_remesh"] is True
    assert res["uses_future_frames"] is False
    assert res["max_h_over_l0_in_lookahead"] > 1.0
    assert res["marked_lookahead_count"] > 0


def test_path_ahead_trigger_silent_on_uniform_fine_mesh():
    # l0 = 0.285, grid h = 0.114 -> h/l0 = 0.40 <= 0.50
    nodes, quads, tris, _idx = _make_grid(8, 4, h=0.114)
    d_elem = {e: 0.0 for e in quads}
    d_elem[1] = 0.35
    res = pat.check_path_ahead_trigger(
        nodes, quads, tris, d_elem,
        l0_mm=0.285, h_over_l0_limit=0.50, d_front=0.20, d_max_intact=0.45, lookahead_l0=3.0,
    )
    assert res["should_remesh"] is False
    assert res["marked_total_count"] == 0
    assert res["max_h_over_l0_in_lookahead"] <= 0.401


def test_path_ahead_trigger_respects_bc_collar_and_broken_mask():
    nodes, quads, tris, idx = _make_grid(6, 4, h=0.30)
    d_elem = {e: 0.0 for e in quads}
    d_elem[1] = 0.80  # already broken (>= 0.45)
    d_elem[2] = 0.25  # active intact front
    bc_nodes = {idx[(i, 4)] for i in range(7)}  # top row BC
    res = pat.check_path_ahead_trigger(
        nodes, quads, tris, d_elem,
        l0_mm=0.285, bc_nodes=bc_nodes, exclude_bc_rings=1,
        h_over_l0_limit=0.50, d_front=0.20, d_max_intact=0.45, lookahead_l0=10.0,
    )
    marked = set(res["marked_eids"])
    assert 1 not in marked  # broken excluded
    assert 2 not in marked or res["d_max_intact"] > 0.25
    # No top-row element marked
    top_elems = {e for e, c in quads.items() if any(n in bc_nodes for n in c)}
    assert not (marked & top_elems)


def test_path_ahead_trigger_fallback_front():
    nodes, quads, tris, _idx = _make_grid(4, 4, h=0.30)
    d_elem = {e: 0.05 for e in quads}
    d_elem[1] = 0.12  # below d_front=0.20
    res = pat.check_path_ahead_trigger(
        nodes, quads, tris, d_elem,
        l0_mm=0.285, h_over_l0_limit=0.50, d_front=0.20, lookahead_l0=3.0,
    )
    assert res["used_fallback_front"] is True
    assert res["should_remesh"] is True


def _verify_offline_package_manifests(pkg_dir: Path):
    for stage in ("dc", "solve"):
        sdir = pkg_dir / stage
        mans = list(sdir.glob("M1_*_MANIFEST.json"))
        assert len(mans) == 1, f"Expected 1 manifest in {sdir}, got {mans}"
        m = json.loads(mans[0].read_text(encoding="utf-8"))
        assert m["execution_authorization_status"] == "OFFLINE_PREP_ONLY_DO_NOT_SUBMIT"
        assert m["max_submissions"] == 0
        assert len(m["operation_id"]) <= 64, f"operation_id > 64 chars: {m['operation_id']}"
        assert m["uel_sha256"].upper() == EXP_V5_R2_UEL_SHA
        for fn, expected_sha in m["files"].items():
            fp = sdir / fn
            assert fp.is_file(), f"Missing {fp}"
            assert _sha_low(fp) == expected_sha.lower(), f"SHA mismatch {fp}"


def test_case1_donor_v8_h05_package_integrity():
    pkg = PKG_BASE / "P0_case1_c00_exp5_r2_donor_v8_h05_entryq"
    sum_p = pkg / "PACKAGE_BUILD_SUMMARY.json"
    assert sum_p.is_file()
    s = json.loads(sum_p.read_text(encoding="utf-8"))
    assert s["status"] == "OFFLINE_PREP_ONLY_DO_NOT_SUBMIT"
    assert s["hpc_submissions"] == 0
    assert s["uel_r2_sha256"] == EXP_V5_R2_UEL_SHA
    assert s["frozen_baseline_uel_sha256"] == FROZEN_UEL_SHA
    conf = s["mesh_comparison"]["refined_v8_h05_donor"]["conformity"]
    assert conf["conforming_q4_t3"] is True
    assert conf["hanging_ties"] == 0
    assert conf["t_junctions"] == 0
    ahead = s["mesh_comparison"]["refined_v8_h05_donor"]["roi_3l0_ahead_x_ge_0p5"]
    assert ahead["h_mean_max_mm"] <= 0.00375
    assert ahead["max_h_over_l0"] <= 0.50
    crit = s["early_trigger_and_success_criterion"]
    assert crit["early_trigger_max_d"] == pytest.approx(0.30)
    assert crit["normal_peak_rf2_kN"] == pytest.approx(0.79323279)
    _verify_offline_package_manifests(pkg)


def test_case3_pathahead_h05_package_integrity():
    pkg = PKG_BASE / "P3_case3_c04_exp5_r2_pathahead_h05_entryq"
    sum_p = pkg / "PACKAGE_BUILD_SUMMARY.json"
    assert sum_p.is_file()
    s = json.loads(sum_p.read_text(encoding="utf-8"))
    assert s["status"] == "OFFLINE_PREP_ONLY_DO_NOT_SUBMIT"
    assert s["hpc_submissions"] == 0
    assert s["trigger_before"]["should_remesh"] is True
    assert s["trigger_before"]["uses_future_frames"] is False
    # 137 -> 3 remaining transition elements after flank-aware transfer shifted d_elem>=0.20 by 1 tiny ring
    assert s["trigger_after"]["marked_lookahead_count"] < s["trigger_before"]["marked_lookahead_count"]
    assert s["trigger_after"]["marked_lookahead_count"] <= 5
    assert s["offline_reeq_checks"]["single_pass"]["converged"] is True
    assert abs(s["offline_reeq_checks"]["single_pass"]["rf2_jump_pct"]) <= 5.0
    assert abs(s["offline_reeq_checks"]["staggered_10inc_proxy"]["rf2_jump_pct"]) <= 5.0
    assert s["offline_reeq_checks"]["single_pass"]["heal_d_gt_1e7"] == 0
    assert s["conformity"]["conforming_q4_t3"] is True
    assert s["conformity"]["hanging_ties"] == 0
    assert all(h["hole_interior_untouched"] for h in s["hole_checks"])
    assert s["delta_u2_mm"] == pytest.approx(0.010, abs=1e-6)
    assert s["step1_time_controls"] == "60,60,70,80,75,4,100,10"
    _verify_offline_package_manifests(pkg)
