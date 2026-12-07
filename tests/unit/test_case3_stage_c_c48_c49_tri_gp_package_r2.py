#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Focused unit, host-selection parity, conflicting-key, deterministic-rebuild,
and governance tests for the isolated Case 3 Stage C C48 -> C49 R2 package:

    models/pandey_kumar_mode1/297_method_c_case3_stage_c_c48_c49_tri_gp_fix_r2/

ZERO local Abaqus runs, ZERO HPC submissions, ZERO SSH connections,
ZERO edits to shared engines, frozen UELs, legacy Case 3 orchestrators, or Package 296.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.hpc import mode1_execution_gate as gate  # noqa: E402
from scripts.state_transfer import isoparametric_gp_transfer as shared_iso  # noqa: E402
from scripts.validation.build_case3_stage_c_c48_c49_tri_gp_package_r2 import (  # noqa: E402
    AUTH_FILENAME,
    DECK_FILENAME,
    DEFAULT_AUDIT_JSON,
    FROZEN_UEL_290_SHA,
    FROZEN_UEL_ROOT_SHA,
    JOB_ID,
    ORCH_FILENAME,
    PBS_FILENAME,
    PKG_DIR,
    PKG171_R12_INC_SHA,
    R1_PKG_DIR,
    SOURCE_PATHS,
    _load_module_no_bytecode,
    build_package_r2,
    run_stage_a_and_r2_diagnostics,
    sha256_file,
    verify_pinned_sources,
)
from scripts.validation.verify_method_c_triangle_gp_stage_ab import (  # noqa: E402
    verify_case125_isolation,
    verify_package171_r12_bitwise,
)


def test_01_pinned_sources_r1_package_shared_engines_and_frozen_uels_untouched() -> None:
    verified = verify_pinned_sources()
    assert verified["frozen_uel_case3"] == FROZEN_UEL_290_SHA
    assert verified["frozen_uel_root"] == FROZEN_UEL_ROOT_SHA
    assert sha256_file(PKG_DIR / "f42_mixed_uel.for") == FROZEN_UEL_290_SHA
    assert sha256_file(PKG_DIR / "job_notifications.sh") == verified["job_notifications_sh"]
    assert sha256_file(PKG_DIR / DECK_FILENAME) == verified["r1_patched_deck"]

    # Zero __pycache__ inside both R1 and R2 package directories
    assert not list(PKG_DIR.rglob("__pycache__")), "R2 package directory must not contain __pycache__"
    assert not list(R1_PKG_DIR.rglob("__pycache__")), "Preserved R1 package directory must not contain __pycache__"

    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["shared_engines_modified"] is False
    assert manifest["frozen_uel_modified"] is False
    assert manifest["legacy_case3_orchestrators_modified"] is False
    assert manifest["prior_packages_modified"] is False
    assert manifest["physical_validation_status"] == "UNVALIDATED_OFFLINE_ONLY"
    assert manifest["derived_from"]["r2_vs_r1_deck_bitwise_identical"] is True
    for fname, meta in manifest["files"].items():
        fpath = PKG_DIR / fname
        assert fpath.is_file(), f"Missing manifest file: {fname}"
        assert sha256_file(fpath) == meta["sha256"]
        assert fpath.stat().st_size == meta["bytes"]


def test_02_focused_actual_vs_audited_host_selection_interface_fallback_and_shortcut() -> None:
    r1_mod = _load_module_no_bytecode(SOURCE_PATHS["r1_patched_orchestrator"][0], "test_r2_r1_host_ref")
    r2_mod = _load_module_no_bytecode(PKG_DIR / ORCH_FILENAME, "test_r2_host_mod")

    # (a) Shared-edge interface: large donor quad 1 visited BEFORE small donor tri 2 (closer centroid)
    m_iface_d = {
        "nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (2.0, 2.0), 4: (0.0, 2.0), 5: (2.2, 0.5), 6: (2.0, 1.0)},
        "quads": {1: [1, 2, 3, 4]},
        "tris": {2: [2, 5, 6]},
    }
    h_iface = {(1, 1): 10.0, (1, 2): 10.0, (1, 3): 10.0, (1, 4): 10.0, (2, 1): 99.0}

    # Receiver triangle with centroid at (2.0, 0.5) on shared edge
    m_rtri = {"nodes": {1: (1.9, 0.4), 2: (2.1, 0.4), 3: (2.0, 0.7)}, "quads": {}, "tris": {10: [1, 2, 3]}}
    r1_h, r1_aud = r1_mod.transfer_gp_history(m_iface_d, h_iface, m_rtri, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0, return_audit=True)
    r2_h, r2_aud = r2_mod.transfer_gp_history(m_iface_d, h_iface, m_rtri, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0, return_audit=True)
    assert r1_h[(10, 1)] == 99.0 and r1_aud["tri_host_types"][10] == 4  # R1 deterministic bug reproduced
    assert r2_h[(10, 1)] == 99.0 and r2_aud["tri_host_eids"][10] == 2 and r2_aud["tri_host_types"][10] == 3

    # Receiver quad with GP2 at (2.0, 0.5) on shared edge
    hx, hy = 0.2, 0.2
    xm = 2.0 - shared_iso.Q_GAUSS * (hx / 2.0)
    ym = 0.5 + shared_iso.Q_GAUSS * (hy / 2.0)
    m_rquad = {
        "nodes": {
            1: (xm - hx / 2, ym - hy / 2),
            2: (xm + hx / 2, ym - hy / 2),
            3: (xm + hx / 2, ym + hy / 2),
            4: (xm - hx / 2, ym + hy / 2),
        },
        "quads": {20: [1, 2, 3, 4]},
        "tris": {},
    }
    r1_qh, r1_qaud = r1_mod.transfer_gp_history(m_iface_d, h_iface, m_rquad, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0, return_audit=True)
    r2_qh, r2_qaud = r2_mod.transfer_gp_history(m_iface_d, h_iface, m_rquad, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0, return_audit=True)
    assert r1_qh[(20, 2)] == 99.0 and r1_qaud["quad_host_types"][(20, 2)] == 4  # R1 deterministic bug reproduced
    assert r2_qh[(20, 2)] == 99.0 and r2_qaud["quad_host_eids"][(20, 2)] == 2 and r2_qaud["quad_host_types"][(20, 2)] == 3

    # (b) Fallback tie-breaking parity: two donor elements outside receiver centroid with c_dist differing by 2e-13 (<1e-12)
    # Donor quad 1: [-1.0, 0.0] x [0, 1] (centroid (-0.5, 0.5)); Donor tri 2: [0.02 + 2e-13, 0.12] x ...
    # Construct two quads equidistant within 2e-13 in containment distance:
    # Quad 1: [0, 1] x [0, 1] -> for px = 1.005, xi = 2*1.005 - 1 = 1.01 -> c_dist = 0.01 (centroid x=0.5, c2=0.255)
    # Quad 2: [1.01 + 2e-13, 1.21 + 2e-13] x [0, 1] -> Wait: hx=0.2, px=1.005 -> xi = 2*(1.005 - (1.01+2e-13))/0.2 - 1 = -1.05...
    # Simpler: Quad 1 has hx=1.0 on [0, 1] (c_dist at px=1.005 is 0.01); Quad 2 has hx=0.5 on [1.0075 + 1e-13, 1.5075 + 1e-13]
    # At px=1.005: xi2 = 2*(1.005 - 1.0075 - 1e-13)/0.5 - 1 = -1.01 - 4e-13 -> c_dist2 = 0.01 + 4e-13 > c_dist1 = 0.01,
    # while centroid2 x = 1.2575 is MUCH closer to 1.005 (dist=0.2525) than centroid1 x = 0.5 (dist=0.505)!
    # Shared engine uses strict `c_dist < best_c_dist` -> picks Quad 1 (H=11.0).
    # R1 used `(cd < b_cd - 1e-12) or (abs(cd - b_cd) <= 1e-12 and c2 < b_c2)` -> falsely audited Quad 2!
    m_fb_d = {
        "nodes": {
            1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0),
            5: (1.0075 + 1e-13, 0.0), 6: (1.5075 + 1e-13, 0.0), 7: (1.5075 + 1e-13, 1.0), 8: (1.0075 + 1e-13, 1.0),
        },
        "quads": {1: [1, 2, 3, 4], 2: [5, 6, 7, 8]},
        "tris": {},
    }
    h_fb = {(1, g): 11.0 for g in range(1, 5)}
    h_fb.update({(2, g): 77.0 for g in range(1, 5)})
    # Receiver tri centroid at (1.005, 0.5)
    m_fb_rtri = {"nodes": {1: (1.004, 0.4), 2: (1.006, 0.4), 3: (1.005, 0.7)}, "quads": {}, "tris": {30: [1, 2, 3]}}
    r2_fb_h, r2_fb_aud = r2_mod.transfer_gp_history(m_fb_d, h_fb, m_fb_rtri, slit_y=-10.0, slit_a0=-10.0, bin_size=0.5, return_audit=True)
    assert r2_fb_h[(30, 1)] == 11.0
    assert r2_fb_aud["tri_host_eids"][30] == 1
    assert r2_fb_aud["tri_fallback_count"] == 1

    # (c) Same-mesh shortcut parity on receiver quad
    m_same_d = {"nodes": {1: (0.0, 0.0), 2: (1.0, 0.0), 3: (1.0, 1.0), 4: (0.0, 1.0)}, "quads": {1: [1, 2, 3, 4]}, "tris": {}}
    h_same = {(1, 1): 1.0, (1, 2): 2.0, (1, 3): 3.0, (1, 4): 4.0}
    r2_sh, r2_saud = r2_mod.transfer_gp_history(m_same_d, h_same, m_same_d, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0, return_audit=True)
    assert all(r2_sh[(1, g)] == float(g) for g in range(1, 5))
    assert all(r2_saud["quad_host_eids"][(1, g)] == 1 for g in range(1, 5))


def test_03_focused_conflicting_normalized_gp_keys_and_aliases() -> None:
    r1_mod = _load_module_no_bytecode(SOURCE_PATHS["r1_patched_orchestrator"][0], "test_r2_r1_keys_ref")
    r2_mod = _load_module_no_bytecode(PKG_DIR / ORCH_FILENAME, "test_r2_keys_mod")

    m_d = {"nodes": {1: (0.0, 0.0), 2: (2.0, 0.0), 3: (0.0, 2.0)}, "quads": {}, "tris": {1: [1, 2, 3]}}
    m_r = {"nodes": {1: (0.1, 0.1), 2: (0.6, 0.1), 3: (0.6, 0.6), 4: (0.1, 0.6)}, "quads": {10: [1, 2, 3, 4]}, "tris": {}}

    # Confirm R1 silently overwrote / ignored conflicts
    assert r1_mod.transfer_gp_history(m_d, {(1, 1): 10.0, "1_1": 25.0}, m_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)[(10, 1)] == 25.0
    assert r1_mod.transfer_gp_history(m_d, {"1,1": 10.0, "1_1": 25.0}, m_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)[(10, 1)] == 25.0
    assert r1_mod.transfer_gp_history(m_d, {(1, 1): 10.0, (1, 0): 25.0}, m_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)[(10, 1)] == 10.0

    # Confirm R2 fails closed on every conflicting alias representation
    conflicting_dicts = [
        {(1, 1): 10.0, "1_1": 25.0},
        {"1,1": 10.0, "1_1": 25.0},
        {(1, 1): 10.0, ("1", "1"): 25.0},
        {" 1 , 1 ": 10.0, (1, 1): 25.0},
        {(1, 1): 10.0, (1, 0): 25.0},
        {(1, 1): True},
    ]
    for bad_h in conflicting_dicts:
        with pytest.raises(ValueError):
            r2_mod.transfer_gp_history(m_d, bad_h, m_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)

    # Malformed arity / mixed delimiters / boolean key components raise KeyError
    malformed_dicts = [
        {(1, 1, 99): 10.0},
        {"1_1_2": 10.0},
        {"1_1,2": 10.0},
        {(True, 1): 10.0},
        {"bad": 10.0},
    ]
    for bad_k in malformed_dicts:
        with pytest.raises(KeyError):
            r2_mod.transfer_gp_history(m_d, bad_k, m_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)

    # Idempotent equal aliases succeed deterministically
    out_idemp = r2_mod.transfer_gp_history(m_d, {(1, 1): 12.5, "1_1": 12.5, "1,1": 12.5}, m_r, slit_y=-10.0, slit_a0=-10.0, bin_size=1.0)
    assert max(abs(out_idemp[(10, g)] - 12.5) for g in range(1, 5)) <= 1e-14


def test_04_stage_a_t1_to_t8_and_c48_c49_combined_operator_audit() -> None:
    legacy_mod = _load_module_no_bytecode(SOURCE_PATHS["c3_orch_290_base"][0], "test_r2_legacy_ref")
    r1_mod = _load_module_no_bytecode(SOURCE_PATHS["r1_patched_orchestrator"][0], "test_r2_r1_ref")
    r2_mod = _load_module_no_bytecode(PKG_DIR / ORCH_FILENAME, "test_r2_mod")

    diag = run_stage_a_and_r2_diagnostics(r2_mod, r1_mod, legacy_mod)
    for key in (
        "T1_tri_to_quad",
        "T2_quad_to_tri",
        "T3_tri_to_tri",
        "T4_slit_flank_separation",
        "T5_fail_closed_and_fallback",
        "T6_convex_clamp_bounds",
        "T7_interface_actual_vs_audited_host_parity",
        "T8_conflicting_normalized_gp_keys_rejection",
    ):
        assert diag[key]["passed"] is True, f"Check {key} failed: {diag[key]}"

    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    iso = manifest["combined_history_operator_deck_isolation"]
    assert iso["total_lines"] == 160102
    assert iso["non_ic_line_differences"] == 0
    assert iso["ic_solution_line_differences"] == 2656
    assert iso["isolates_combined_history_transfer_operator_ic_only"] is True
    assert iso["isolates_individual_sub_mechanisms"] is False
    assert len(iso["simultaneous_operator_changes"]) == 3

    parity = manifest["c48_c49_actual_vs_audited_host_parity"]
    assert parity["total_gps_checked"] == 89924
    assert parity["quad_host_eid_mismatches"] == 0
    assert parity["quad_host_type_mismatches"] == 0
    assert parity["tri_host_eid_mismatches"] == 0
    assert parity["tri_host_type_mismatches"] == 0
    assert parity["exact_100pct_actual_vs_audited_parity"] is True

    key_audit = manifest["c48_donor_key_integrity_audit"]
    assert key_audit["raw_key_count"] == 67345
    assert key_audit["normalized_key_count"] == 67345
    assert key_audit["duplicate_conflicting_count"] == 0
    assert key_audit["tri_both_gp0_and_gp1_count"] == 0

    pf = manifest["per_family_divergence_patched_vs_legacy"]
    assert pf["all_gps"]["count"] == 89924
    assert pf["receiver_quads_from_donor_tris_H1_over_3"]["count"] == 718
    assert math.isclose(pf["receiver_quads_from_donor_tris_H1_over_3"]["max_abs_diff_mpa"], 40.772341410319015, rel_tol=1e-9)
    assert pf["receiver_tris_from_donor_quads_mean_vs_bilinear"]["count"] == 479
    assert math.isclose(pf["receiver_tris_from_donor_quads_mean_vs_bilinear"]["max_abs_diff_mpa"], 10.610624551773071, rel_tol=1e-9)
    assert pf["receiver_tris_from_donor_tris_H1_over_3"]["count"] == 13
    assert math.isclose(pf["receiver_tris_from_donor_tris_H1_over_3"]["max_abs_diff_mpa"], 0.0002012323820963502, rel_tol=1e-9)


def test_05_smoke_import_and_mode1_execution_gate_validation() -> None:
    proc = subprocess.run(
        [sys.executable, "-B", str(PKG_DIR / "smoke_import.py")],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "STAGE_C_C48_C49_R2_SMOKE_IMPORT_PASS" in proc.stdout

    batch, manifest_sha, files = gate.validate_manifest(PKG_DIR / AUTH_FILENAME, root=REPO_ROOT)
    assert len(manifest_sha) == 64
    assert batch["automatic_retry"] is False
    assert batch["max_submissions"] == 1
    assert len(batch["jobs"]) == 1
    assert batch["jobs"][0]["id"] == JOB_ID
    assert files["f42_mixed_uel.for"] == FROZEN_UEL_290_SHA.lower()

    pbs_txt = (PKG_DIR / PBS_FILENAME).read_text(encoding="utf-8")
    assert "#PBS -m abe" in pbs_txt
    assert "job_notifications.sh" in pbs_txt
    assert "notification_install_terminal_trap" in pbs_txt
    assert DECK_FILENAME in pbs_txt


def test_06_regression_scope_package171_r12_bitwise_and_case125_isolation() -> None:
    pkg171 = verify_package171_r12_bitwise()
    assert pkg171["bitwise_identical"] is True
    assert pkg171["in_memory_rebuilt_inc_sha256"] == PKG171_R12_INC_SHA
    iso = verify_case125_isolation()
    assert iso["all_isolated"] is True


def test_07_deterministic_rebuild_byte_for_byte_parity(tmp_path: Path) -> None:
    rebuilt_dir = tmp_path / "rebuilt_297"
    build_package_r2(out_dir=rebuilt_dir, audit_json_path=None, include_regression_checks=False)

    expected_files = sorted(p.name for p in PKG_DIR.iterdir() if p.is_file())
    rebuilt_files = sorted(p.name for p in rebuilt_dir.iterdir() if p.is_file())
    assert rebuilt_files == expected_files
    assert len(expected_files) == 9
    for fname in expected_files:
        assert (rebuilt_dir / fname).read_bytes() == (PKG_DIR / fname).read_bytes(), f"Mismatch for {fname}"


def test_08_governance_scrutiny_and_unproven_cause_discipline() -> None:
    audit = json.loads(DEFAULT_AUDIT_JSON.read_text(encoding="utf-8"))
    gov = audit["governance"]
    assert gov["hpc_submissions"] == 0
    assert gov["hpc_ssh_connections"] == 0
    assert gov["local_solver_runs"] == 0
    assert gov["local_datachecks_executed"] == 0
    assert gov["shared_engine_edits"] == 0
    assert gov["frozen_uel_edits"] == 0
    assert gov["legacy_orchestrator_edits"] == 0
    assert gov["r1_package_296_edits"] == 0
    assert gov["physical_validation_status"] == "UNVALIDATED_OFFLINE_ONLY"
    assert gov["causal_evidence_status"] == "PLANNED"

    scrutiny = gov["review_scrutiny"]
    assert scrutiny["archived_review_handoff_id"] == "HND-METHODC-CASE3-STAGEC-PKG-20261207-001"
    assert scrutiny["archived_review_preserved_untouched"] is True
    assert scrutiny["user_reported_pad_duplicate_paste"] is True
    assert scrutiny["transaction_resent"] is False
    assert scrutiny["muse_local_windows_override_accepted"] is False

    unfixed = audit["explicit_unfixed_issues_preserved"]
    assert unfixed["early_cycle_1_hold_jump"]["cause_status"] == "UNPROVEN_HYPOTHESIS_ONLY"
    assert unfixed["cycle22_fixed_load_rupture_1425070"]["status"] == "UNFIXED_REQUIRES_CONTROLLED_SOLVER_INVESTIGATION"
