#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit, dry-run, schema, per-family attribution, clean-checkout determinism, and
governance-boundary tests for the isolated Case 3 Stage C C48 -> C49 triangle
GP history transfer fix package:

    models/pandey_kumar_mode1/296_method_c_case3_stage_c_c48_c49_tri_gp_fix_r1/

ZERO Abaqus solver executions, ZERO datachecks, ZERO PBS/HPC submissions,
ZERO edits to frozen UELs, shared engines, or legacy Case 3 orchestrators.
"""

from __future__ import annotations

import json
import math
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.hpc import mode1_execution_gate as gate  # noqa: E402
from scripts.validation.build_case3_stage_c_c48_c49_tri_gp_package import (  # noqa: E402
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
    SOURCE_PATHS,
    _load_module_no_bytecode,
    build_package,
    run_stage_a_on_patched_orchestrator,
    sha256_file,
    verify_pinned_sources,
)
from scripts.validation.verify_method_c_triangle_gp_stage_ab import (  # noqa: E402
    verify_case125_isolation,
    verify_package171_r12_bitwise,
)


def test_01_pinned_sources_shared_engines_and_frozen_uels_untouched() -> None:
    verified = verify_pinned_sources()
    assert verified["frozen_uel_case3"] == FROZEN_UEL_290_SHA
    assert verified["frozen_uel_root"] == FROZEN_UEL_ROOT_SHA
    assert sha256_file(PKG_DIR / "f42_mixed_uel.for") == FROZEN_UEL_290_SHA
    assert sha256_file(PKG_DIR / "job_notifications.sh") == verified["job_notifications_sh"]

    # Verify zero __pycache__ artifacts inside package directory
    assert not list(PKG_DIR.rglob("__pycache__")), "Package directory must not contain __pycache__"

    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["shared_engines_modified"] is False
    assert manifest["frozen_uel_modified"] is False
    assert manifest["legacy_case3_orchestrators_modified"] is False
    assert manifest["prior_packages_modified"] is False
    assert "ZERO_PBS" in manifest["execution_status"]
    for fname, meta in manifest["files"].items():
        fpath = PKG_DIR / fname
        assert fpath.is_file(), f"Missing manifest file: {fname}"
        assert sha256_file(fpath) == meta["sha256"]
        assert fpath.stat().st_size == meta["bytes"]


def test_02_stage_a_t1_to_t6_directly_on_package_local_patched_orchestrator() -> None:
    legacy_mod = _load_module_no_bytecode(SOURCE_PATHS["c3_orch_290_base"][0], "test_c3_legacy_ref")
    patched_mod = _load_module_no_bytecode(PKG_DIR / ORCH_FILENAME, "test_c3_stage_c_patched")

    stage_a = run_stage_a_on_patched_orchestrator(patched_mod, legacy_mod)
    for key in (
        "T1_tri_to_quad",
        "T2_quad_to_tri",
        "T3_tri_to_tri",
        "T4_slit_flank_separation",
        "T5_fail_closed_and_fallback",
        "T6_convex_clamp_bounds",
    ):
        assert stage_a[key]["passed"] is True, f"Stage A check {key} failed: {stage_a[key]}"


def test_03_single_variable_c48_c49_deck_isolation_and_per_family_attribution() -> None:
    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))

    # Prove single-variable IC-only isolation
    iso = manifest["single_variable_deck_isolation"]
    assert iso["non_ic_line_differences"] == 0
    assert iso["ic_solution_line_differences"] > 0
    assert iso["strictly_single_variable_ic_only_diff"] is True

    # Prove %14.7e round-trip accuracy of written deck ICs
    rt = manifest["deck_ic_roundtrip_verification"]
    assert rt["quad_ic_vs_patched_max_mpa"] <= 5.0e-5
    assert rt["tri_ic_vs_patched_max_mpa"] <= 5.0e-5
    assert rt["quad_ic_vs_legacy_max_mpa"] > 40.0
    assert rt["tri_ic_vs_legacy_max_mpa"] > 10.0

    # Verify exact per-family GP counts sum to total 89,924 GPs with 100.0% coverage (0 fallbacks)
    pf = manifest["per_family_divergence_patched_vs_legacy"]
    assert pf["all_gps"]["count"] == 89924
    assert pf["receiver_quads_all"]["count"] == 89432
    assert pf["receiver_tris_all"]["count"] == 492
    assert (
        pf["receiver_quads_from_donor_quads"]["count"]
        + pf["receiver_quads_from_donor_tris_H1_over_3"]["count"]
        == 89432
    )
    assert (
        pf["receiver_tris_from_donor_tris_H1_over_3"]["count"]
        + pf["receiver_tris_from_donor_quads_mean_vs_bilinear"]["count"]
        == 492
    )

    assert pf["receiver_quads_from_donor_tris_H1_over_3"]["count"] == 718
    assert math.isclose(pf["receiver_quads_from_donor_tris_H1_over_3"]["max_abs_diff_mpa"], 40.772341410319015, rel_tol=1e-9)
    assert pf["receiver_tris_from_donor_tris_H1_over_3"]["count"] == 13
    assert math.isclose(pf["receiver_tris_from_donor_tris_H1_over_3"]["max_abs_diff_mpa"], 0.0002012323820963502, rel_tol=1e-9)
    assert pf["receiver_tris_from_donor_quads_mean_vs_bilinear"]["count"] == 479
    assert math.isclose(pf["receiver_tris_from_donor_quads_mean_vs_bilinear"]["max_abs_diff_mpa"], 10.610624551773071, rel_tol=1e-9)
    assert pf["receiver_quads_from_donor_quads"]["count_gt_1e4"] == 0

    ta = manifest["transfer_audit_summary"]
    assert ta["gp_coverage_pct"] == 100.0
    assert ta["fallback_total_count"] == 0
    assert ta["patched_min_h_mpa"] >= 0.0
    assert ta["patched_max_h_mpa"] <= ta["donor_max_h_mpa"] + 1e-12

    integ = manifest["reconstructed_domain_integrals"]
    assert abs(integ["patched_vs_donor_int_h_delta_pct"]) < abs(integ["legacy_vs_donor_int_h_delta_pct"])
    assert integ["patched_vs_legacy_int_h_tri_delta_pct"] > 4.0


def test_04_package_smoke_import_and_mode1_execution_gate_validation() -> None:
    # Run standalone smoke_import.py without writing bytecode
    proc = subprocess.run(
        [sys.executable, "-B", str(PKG_DIR / "smoke_import.py")],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=True,
    )
    assert "STAGE_C_C48_C49_SMOKE_IMPORT_PASS" in proc.stdout

    # Validate batch authorization manifest with guarded execution gate
    batch, manifest_sha, files = gate.validate_manifest(PKG_DIR / AUTH_FILENAME, root=REPO_ROOT)
    assert len(manifest_sha) == 64
    assert batch["automatic_retry"] is False
    assert batch["max_submissions"] == 1
    assert len(batch["jobs"]) == 1
    job = batch["jobs"][0]
    assert job["id"] == JOB_ID
    assert job["cpus"] == 1
    assert job["memory_gb"] == 16
    assert job["walltime_hours"] == 4
    assert job["execution"] == "single-rank serial"
    assert job["queue"] == "entry_imfdfkmq"
    assert files["f42_mixed_uel.for"] == FROZEN_UEL_290_SHA.lower()

    # Check dual-channel notification contract presence in PBS script
    pbs_txt = (PKG_DIR / PBS_FILENAME).read_text(encoding="utf-8")
    assert "#PBS -m abe" in pbs_txt
    assert "#PBS -M pr21vyci@mailserver.tu-freiberg.de" in pbs_txt
    assert "job_notifications.sh" in pbs_txt
    assert "notify_start" in pbs_txt
    assert "notification_install_terminal_trap" in pbs_txt
    assert "cpus=1" in pbs_txt
    assert DECK_FILENAME in pbs_txt


def test_05_regression_scope_package171_r12_bitwise_and_case125_isolation() -> None:
    pkg171 = verify_package171_r12_bitwise()
    assert pkg171["c5_donor_elements"] == 12996
    assert pkg171["c6_receiver_elements"] == 15252
    assert pkg171["triangle_elements_count"] == 0
    assert pkg171["bitwise_identical"] is True
    assert pkg171["in_memory_rebuilt_inc_sha256"] == PKG171_R12_INC_SHA

    iso = verify_case125_isolation()
    assert iso["all_isolated"] is True


def test_06_deterministic_rebuild_byte_for_byte_parity(tmp_path: Path) -> None:
    rebuilt_dir = tmp_path / "rebuilt_296"
    build_package(out_dir=rebuilt_dir, audit_json_path=None, include_regression_checks=False)

    expected_files = sorted(p.name for p in PKG_DIR.iterdir() if p.is_file())
    rebuilt_files = sorted(p.name for p in rebuilt_dir.iterdir() if p.is_file())
    assert rebuilt_files == expected_files
    assert len(expected_files) == 9

    for fname in expected_files:
        orig_bytes = (PKG_DIR / fname).read_bytes()
        new_bytes = (rebuilt_dir / fname).read_bytes()
        assert new_bytes == orig_bytes, f"Rebuild byte mismatch for {fname}"


def test_07_honest_limitations_and_hpc_blocker_preserved() -> None:
    audit = json.loads(DEFAULT_AUDIT_JSON.read_text(encoding="utf-8"))
    gov = audit["governance"]
    assert gov["hpc_submissions"] == 0
    assert gov["solver_runs"] == 0
    assert gov["datachecks_executed"] == 0
    assert gov["shared_engine_edits"] == 0
    assert gov["frozen_uel_edits"] == 0
    assert gov["legacy_orchestrator_edits"] == 0
    assert gov["causal_evidence_status"] == "PLANNED"
    assert gov["hpc_connectivity_blocker"]["submission_blocked"] is True
    assert "139.20.68.154" in gov["hpc_connectivity_blocker"]["cluster_response"]

    unfixed = audit["explicit_unfixed_issues_preserved"]
    assert unfixed["early_cycle_1_hold_jump"]["status"] == "UNFIXED_REQUIRES_SOLVER_AND_MESH_CONVERGENCE_STUDY"
    assert unfixed["cycle22_fixed_load_rupture_1425070"]["status"] == "UNFIXED_REQUIRES_CONTROLLED_SOLVER_INVESTIGATION"
    assert len(unfixed["missing_artifacts_preserved"]) >= 5
