#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit, dry-run, and schema verification suite for offline F1640 (294) CP02 -> C6
held-load candidate package.

ZERO Abaqus solver executions, ZERO PBS/HPC submissions, ZERO shared-engine or
frozen-UEL modifications.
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

from scripts.hpc import mode1_execution_gate as gate
from scripts.validation.audit_c5_c6_transfer_conservation_and_stationarity import (
    FROZEN_UEL_CE8_SHA256,
    sha256_file,
)
from scripts.validation.build_f1640_cp02_c6_package import (
    CP02_DONOR_ETOT_KNMM,
    CP02_DONOR_RF2_KN,
    JOB_ID,
    PKG_DIR,
    SOURCE_PATHS,
    TARGET_UY_MM,
    build_package,
    verify_pinned_sources,
)


def test_01_shared_engines_and_frozen_uel_untouched_and_pinned():
    pinned = verify_pinned_sources()
    assert pinned["frozen_uel"] == FROZEN_UEL_CE8_SHA256
    assert sha256_file(PKG_DIR / "f42_mixed_uel.for") == FROZEN_UEL_CE8_SHA256
    assert sha256_file(PKG_DIR / "job_notifications.sh") == pinned["job_notifications_sh"]

    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["execution_status"] == "OFFLINE_PREPARED_ZERO_SOLVER_ZERO_PBS"
    assert manifest["shared_engines_modified"] is False
    assert manifest["frozen_uel_modified"] is False
    for fname, meta in manifest["files"].items():
        fpath = PKG_DIR / fname
        assert fpath.is_file(), f"Missing manifest file: {fname}"
        assert sha256_file(fpath) == meta["sha256"]


def test_02_donor_cutoff_held_load_and_decks_zero_cp03_contamination():
    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    ds = manifest["donor_source"]
    assert "1419499.mmaster02" in ds["checkpoint"]
    assert math.isclose(ds["target_uy_mm"], TARGET_UY_MM, rel_tol=0.0, abs_tol=1e-18)
    assert ds["forward_load_advance_mm"] == 0.0
    assert ds["cp02_pdas_free_nodes"] == 0
    assert math.isclose(ds["donor_reference_force_kN"], CP02_DONOR_RF2_KN, rel_tol=0.0, abs_tol=1e-15)
    assert math.isclose(ds["donor_reference_total_energy_kNmm"], CP02_DONOR_ETOT_KNMM, rel_tol=0.0, abs_tol=1e-15)

    for deck_name in (
        f"{JOB_ID}.inp",
        "F1640_MECHANICAL_DC.inp",
        "F1640_ITER1_MECH.inp",
        "F1640_PHASE_DC.inp",
        "F1640_ITER1_PHASE.inp",
    ):
        txt = (PKG_DIR / deck_name).read_text(encoding="utf-8")
        assert b"\r\n" not in (PKG_DIR / deck_name).read_bytes(), f"CRLF in {deck_name}"
        assert "0.0018703125" not in txt, f"CP03 load leaked into {deck_name}"
        assert "0.0075, 0.0027, 210.0, 0.3, 1.0e-7, 15252" in txt
        assert "*INCLUDE, INPUT=initial_conditions_solution.inc" in txt

    for mech_deck in (f"{JOB_ID}.inp", "F1640_MECHANICAL_DC.inp", "F1640_ITER1_MECH.inp"):
        assert f"N_RP, 2, 2, {TARGET_UY_MM:.17g}" in (PKG_DIR / mech_deck).read_text(encoding="utf-8")

    # Verify all explicit differences vs 1420429 are documented
    diffs = manifest["explicit_differences_vs_1420429_baseline"]
    assert len(diffs) >= 5
    assert "1_donor_and_load" in diffs and "3_package_local_driver_and_gap_c5c6_07" in diffs


def test_03_option_a_t0_transfer_conservation_and_bounds():
    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    t0 = manifest["offline_t0_transfer_verification"]
    assert t0["nodes_mapped"] == 15559
    assert t0["rejected_nodes"] == 0
    assert t0["slit_flank_violations"] == 0
    assert 0.0 <= t0["d_min"] <= t0["d_max"] <= 1.0
    assert t0["h_min_kN_per_mm2"] >= 0.0
    assert t0["nonuniform_h_pct"] > 99.0
    assert abs(t0["e_tot_drift_vs_cp02_pct"]) <= 2.0
    assert abs(t0["int_h_drift_vs_cp02_pct"]) < 0.01
    # Unmodified SpatialTransferMapper (nx=50) selects Option A (LOWER 6437) -> 6689 exceeding GPs & 1301 free nodes
    assert t0["psi_exceeding_h0_gp_count"] == 6689
    assert t0["d0_h0_pdas_free_nodes"] == 1301
    n7685 = manifest["node_7685_selection"]
    assert "Option A" in n7685["choice"]
    assert "NOT claimed optimal physics" in n7685["scientific_rationale"]


def test_04_package_local_driver_gap_c5c6_07_and_dry_run_deck_synthesis(tmp_path: Path):
    drv_path = PKG_DIR / "driver_f1640_cp02_c6_coupled_pdas.py"
    drv_src = drv_path.read_text(encoding="utf-8")
    assert "c4_to_c5_spatial_mapping" not in drv_src
    assert "c3_int_to_c4_spatial_mapping" in drv_src
    assert "0.17992419004440308" not in drv_src
    assert "0.00022639903" not in drv_src
    assert "0.0018703125442191958" not in drv_src
    assert "1.0e-5" in drv_src or "1e-5" in drv_src

    if str(PKG_DIR) not in sys.path:
        sys.path.insert(0, str(PKG_DIR))
    import driver_f1640_cp02_c6_coupled_pdas as f1640_drv

    drv = f1640_drv.Package171R12C6PDASDriver(
        package=PKG_DIR,
        output=tmp_path / "dry_out",
        extractor=SOURCE_PATHS["odb_endpoint_extractor"][0],
    )
    drv.load()
    assert abs(drv.target_uy - TARGET_UY_MM) <= 1.0e-18
    mech = drv._deck(1, "mechanical", drv.d0, set(), drv.u0, drv.h0, drv.target_uy)
    phase = drv._deck(1, "phase", drv.d0, {1}, drv.u0, drv.h0, drv.target_uy)
    assert "*Step, name=F1640_Step1_mechanical" in mech
    assert "*Step, name=F1640_Step1_phase" in phase
    assert f"N_RP, 2, 2, {TARGET_UY_MM}" in mech

    smoke = subprocess.run(
        [sys.executable, str(PKG_DIR / "smoke_import.py")],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert smoke.returncode == 0, smoke.stderr
    assert "F1640_SMOKE_IMPORT_PASS" in smoke.stdout


def test_05_mode1_gate_schema_and_dual_channel_notifications_offline():
    auth_path = PKG_DIR / f"{JOB_ID}_AUTHORIZATION.json"
    batch, manifest_sha, files_map = gate.validate_manifest(auth_path, REPO_ROOT)
    assert batch["execution_status"] == "OFFLINE_CANDIDATE_NOT_SUBMITTED"
    assert batch["automatic_retry"] is False
    assert batch["max_submissions"] == 1
    assert len(manifest_sha) == 64
    assert files_map["f42_mixed_uel.for"].upper() == FROZEN_UEL_CE8_SHA256
    assert batch["jobs"][0]["cpus"] == 1
    assert batch["jobs"][0]["memory_gb"] == 16
    assert batch["jobs"][0]["walltime_hours"] == 8

    pbs_txt = (PKG_DIR / f"submit_{JOB_ID}.pbs").read_text(encoding="utf-8")
    assert "#PBS -m abe" in pbs_txt
    assert "job_notifications.sh" in pbs_txt
    assert "notification_install_terminal_trap" in pbs_txt
    assert "notify_start" in pbs_txt
    assert "--no-anderson" in pbs_txt
    assert "--max-outer 140" in pbs_txt

    dry_json = REPO_ROOT / "results/validation/method_c_f1640_package_dry_run_validation.json"
    assert dry_json.is_file()
    dry = json.loads(dry_json.read_text(encoding="utf-8"))
    assert dry["solver_runs_executed"] == 0
    assert dry["pbs_submissions"] == 0
    assert dry["dry_run_checks"]["mode1_gate_schema_valid"] is True


def test_06_deterministic_manifest_ordering_and_rebuild_byte_parity(tmp_path: Path):
    pkg_manifest_path = PKG_DIR / "PACKAGE_MANIFEST.json"
    auth_manifest_path = PKG_DIR / f"{JOB_ID}_AUTHORIZATION.json"
    pkg_raw = pkg_manifest_path.read_text(encoding="utf-8")
    auth_raw = auth_manifest_path.read_text(encoding="utf-8")
    pkg_obj = json.loads(pkg_raw)
    auth_obj = json.loads(auth_raw)

    assert list(pkg_obj["files"].keys()) == sorted(pkg_obj["files"].keys())
    assert list(auth_obj["files"].keys()) == sorted(auth_obj["files"].keys())
    assert list(pkg_obj["pinned_source_sha256"].keys()) == sorted(pkg_obj["pinned_source_sha256"].keys())
    assert pkg_raw == json.dumps(pkg_obj, indent=2, sort_keys=True) + "\n"
    assert auth_raw == json.dumps(auth_obj, indent=2, sort_keys=True) + "\n"

    rebuild_dir = tmp_path / "rebuild_294"
    build_package(pkg_dir=rebuild_dir, write_dry_run_report=False)

    expected_files = sorted(p.name for p in PKG_DIR.iterdir() if p.is_file())
    rebuilt_files = sorted(p.name for p in rebuild_dir.iterdir() if p.is_file())
    assert rebuilt_files == expected_files
    assert len(expected_files) == 18
    for fname in expected_files:
        assert (rebuild_dir / fname).read_bytes() == (PKG_DIR / fname).read_bytes(), (
            f"Rebuild byte mismatch for {fname}"
        )
