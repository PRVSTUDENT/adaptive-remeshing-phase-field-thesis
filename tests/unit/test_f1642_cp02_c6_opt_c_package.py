#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Unit, dry-run, schema, Option C parity, UMATELEM SDV, and rebuild-determinism
verification suite for offline F1642 (295) CP02 -> C6 held-load candidate package.

ZERO Abaqus solver executions, ZERO datachecks, ZERO PBS/HPC submissions,
ZERO edits to frozen UEL CE8D5EDC, shared engines, or package 294.
"""

from __future__ import annotations

import csv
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
from scripts.validation.build_f1642_cp02_c6_opt_c_package import (
    CP02_DONOR_ETOT_KNMM,
    CP02_DONOR_RF2_KN,
    JOB_ID,
    PKG_DIR,
    SOURCE_PATHS,
    TARGET_UY_MM,
    TIE_NODE_ID,
    _load_driver_module_no_bytecode,
    build_package,
    verify_pinned_sources,
)

PKG_294_DIR = REPO_ROOT / "models/pandey_kumar_mode1/294_f1640_c6_cp02_held_load_r1"


def test_01_shared_engines_frozen_uel_and_package_294_untouched():
    pinned = verify_pinned_sources()
    assert pinned["frozen_uel"] == FROZEN_UEL_CE8_SHA256
    assert sha256_file(PKG_DIR / "f42_mixed_uel.for") == FROZEN_UEL_CE8_SHA256
    assert sha256_file(PKG_DIR / "job_notifications.sh") == pinned["job_notifications_sh"]

    # Package 294 deterministic manifests must remain bitwise untouched
    assert sha256_file(PKG_294_DIR / "PACKAGE_MANIFEST.json") == (
        "C744201F73BEC4F9B31930AE82394918B508E9E233499540F4267041E931E7CB"
    )
    assert sha256_file(PKG_294_DIR / "M1_C6_CP02_HELD_LOAD_R1_AUTHORIZATION.json") == (
        "B30FD4F7C85520390398244C3531D146B6E0480DA04AAC017D6D0A8C67AC935E"
    )

    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    assert manifest["execution_status"] == "OFFLINE_PREPARED_ZERO_SOLVER_ZERO_DATACHECK_ZERO_PBS"
    assert manifest["shared_engines_modified"] is False
    assert manifest["frozen_uel_modified"] is False
    assert manifest["package_294_modified"] is False
    assert "OPEN" in manifest["gap_f1640_10_status"]
    for fname, meta in manifest["files"].items():
        fpath = PKG_DIR / fname
        assert fpath.is_file(), f"Missing manifest file: {fname}"
        assert sha256_file(fpath) == meta["sha256"]


def test_02_option_c_node_7685_symmetric_mean_and_15558_node_parity_with_294():
    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    n7 = manifest["node_7685_selection"]
    assert "Option C" in n7["choice"]
    assert "nx=50" in n7["mapper_basis_gap_f1640_diag_01"]

    # Verify exact symmetric mean at Node 7685
    u_lo = n7["host_6437_lower_u_mm"]
    u_hi = n7["host_6551_upper_u_mm"]
    u_opt_c = n7["u_7685_mm"]
    assert math.isclose(u_opt_c[0], 0.5 * (u_lo[0] + u_hi[0]), rel_tol=0.0, abs_tol=1e-18)
    assert math.isclose(u_opt_c[1], 0.5 * (u_lo[1] + u_hi[1]), rel_tol=0.0, abs_tol=1e-18)
    assert math.isclose(n7["d_7685"], 0.5 * (n7["host_6437_lower_d"] + n7["host_6551_upper_d"]), rel_tol=0.0, abs_tol=1e-18)

    # Compare nodal_displacements_initial.csv and nodal_phase_field_initial.csv node-by-node against 294:
    # ONLY Node 7685 may differ!
    def _read_rows(path: Path):
        with path.open("r", encoding="utf-8") as fh:
            r = csv.reader(fh)
            next(r)
            return {int(row[0]): row[1:] for row in r if row}

    u_294 = _read_rows(PKG_294_DIR / "nodal_displacements_initial.csv")
    u_295 = _read_rows(PKG_DIR / "nodal_displacements_initial.csv")
    d_294 = _read_rows(PKG_294_DIR / "nodal_phase_field_initial.csv")
    d_295 = _read_rows(PKG_DIR / "nodal_phase_field_initial.csv")
    assert len(u_295) == 15559 and len(d_295) == 15559

    diff_u_nodes = [n for n in range(1, 15560) if u_294[n] != u_295[n]]
    diff_d_nodes = [n for n in range(1, 15560) if d_294[n] != d_295[n]]
    assert diff_u_nodes == [TIE_NODE_ID]
    assert diff_d_nodes == [TIE_NODE_ID]

    # GP history initial_conditions_solution.inc must be bitwise identical to 294
    assert (PKG_DIR / "initial_conditions_solution.inc").read_bytes() == (
        PKG_294_DIR / "initial_conditions_solution.inc"
    ).read_bytes()


def test_03_option_c_t0_metrics_match_reviewed_matrix():
    manifest = json.loads((PKG_DIR / "PACKAGE_MANIFEST.json").read_text(encoding="utf-8"))
    t0 = manifest["offline_t0_transfer_verification"]
    assert t0["nodes_mapped"] == 15559
    assert t0["rejected_nodes"] == 0
    assert t0["slit_flank_violations"] == 0
    assert 0.0 <= t0["d_min"] <= t0["d_max"] <= 1.0
    assert t0["h_min_kN_per_mm2"] >= 0.0
    assert t0["nonuniform_h_pct"] > 99.0

    # Match reviewed Option C (nx=50) matrix values exactly
    assert math.isclose(t0["e_tot_drift_vs_cp02_pct"], 0.5058, rel_tol=0.0, abs_tol=1e-4)
    assert math.isclose(t0["e_elas_drift_vs_cp02_pct"], 0.681, rel_tol=0.0, abs_tol=1e-3)
    assert math.isclose(t0["e_frac_drift_vs_cp02_pct"], 0.0003, rel_tol=0.0, abs_tol=1e-4)
    assert math.isclose(t0["int_h_drift_vs_cp02_pct"], -0.003319, rel_tol=0.0, abs_tol=1e-5)
    assert math.isclose(t0["psi_max_kN_per_mm2"], 87.90, rel_tol=0.0, abs_tol=0.02)
    assert t0["psi_exceeding_h0_gp_count"] == 6693
    assert t0["d0_h0_pdas_free_nodes"] == 1302
    assert math.isclose(t0["d0_h0_exact_free_solve_max_abs_dd"], 7.5521e-3, rel_tol=0.0, abs_tol=1e-6)

    # Verify GAP-F1640-DIAG-02 and -03 clarifications and strict healing gate
    ds = manifest["donor_source"]
    assert ds["cp02_kkt_exact_free_solve_nodes"] == 0
    assert "11428" in ds["pdas_free_nodes_terminology_note_gap_f1640_diag_02"]
    assert "0.180096" in ds["capacity_estimate_rf2_basis_note_gap_f1640_diag_03"]
    gates = manifest["predeclared_acceptance_thresholds"]
    assert gates["strict_all_outer_raw_healing_min"] == -1.0e-6
    assert gates["delta_d_max"] == 1.0e-5
    assert gates["delta_u_mm_max"] == 1.0e-9
    assert gates["delta_h_kN_per_mm2_max"] == 1.0e-4
    assert gates["kkt_dual_max"] == 1.0e-6


def test_04_umatelem_sdv_decks_and_driver_dry_run_synthesis(tmp_path: Path):
    for deck_name in (
        f"{JOB_ID}.inp",
        "F1642_MECHANICAL_DC.inp",
        "F1642_ITER1_MECH.inp",
        "F1642_PHASE_DC.inp",
        "F1642_ITER1_PHASE.inp",
    ):
        raw = (PKG_DIR / deck_name).read_bytes()
        assert b"\r\n" not in raw, f"CRLF in {deck_name}"
        txt = raw.decode("utf-8")
        assert "0.0018703125" not in txt
        assert "*Element, type=CPE4, elset=UMATELEM" in txt
        assert "   30505," in txt and "   45756," in txt
        assert "*Solid Section, elset=UMATELEM, material=COMPANION_UMAT" in txt
        assert "*Material, name=COMPANION_UMAT" in txt
        assert "210.0, 0.3, 15252.0" in txt
        assert "*Depvar\n20\n" in txt
        assert "*Element Output, elset=UMATELEM\nSDV\n" in txt
        assert "*Element Output, elset=MECH_QUADS" not in txt

    for mech_deck in (f"{JOB_ID}.inp", "F1642_MECHANICAL_DC.inp", "F1642_ITER1_MECH.inp"):
        assert f"N_RP, 2, 2, {TARGET_UY_MM:.17g}" in (PKG_DIR / mech_deck).read_text(encoding="utf-8")

    drv_path = PKG_DIR / "driver_f1642_cp02_c6_opt_c_coupled_pdas.py"
    drv_src = drv_path.read_text(encoding="utf-8")
    assert "c4_to_c5_spatial_mapping" not in drv_src
    assert "c3_int_to_c4_spatial_mapping" in drv_src
    assert "0.17992419004440308" not in drv_src
    assert "*Element Output, elset=UMATELEM\\nSDV\\n" in drv_src
    assert "*Element Output, elset=MECH_QUADS" not in drv_src

    f1642_drv = _load_driver_module_no_bytecode(drv_path)
    drv = f1642_drv.Package171R12C6PDASDriver(
        package=PKG_DIR,
        output=tmp_path / "dry_out",
        extractor=SOURCE_PATHS["odb_endpoint_extractor"][0],
    )
    drv.load()
    assert abs(drv.target_uy - TARGET_UY_MM) <= 1.0e-18
    assert len(drv.mesh.elements) == 15252
    assert len(drv.mesh.nodes) == 15559
    mech = drv._deck(1, "mechanical", drv.d0, set(), drv.u0, drv.h0, drv.target_uy)
    phase = drv._deck(1, "phase", drv.d0, {1}, drv.u0, drv.h0, drv.target_uy)
    assert "*Step, name=F1642_Step1_mechanical" in mech
    assert "*Step, name=F1642_Step1_phase" in phase
    assert "*Element, type=CPE4, elset=UMATELEM" in mech and "*Element, type=CPE4, elset=UMATELEM" in phase
    assert "*Element Output, elset=UMATELEM\nSDV\n" in mech and "*Element Output, elset=UMATELEM\nSDV\n" in phase

    smoke = subprocess.run(
        [sys.executable, "-B", str(PKG_DIR / "smoke_import.py")],
        cwd=str(REPO_ROOT),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    assert smoke.returncode == 0, smoke.stderr
    assert "F1642_SMOKE_IMPORT_PASS" in smoke.stdout


def test_05_mode1_gate_schema_and_dual_channel_notifications_offline():
    auth_path = PKG_DIR / f"{JOB_ID}_AUTHORIZATION.json"
    batch, manifest_sha, files_map = gate.validate_manifest(auth_path, REPO_ROOT)
    assert batch["execution_status"] == "OFFLINE_CANDIDATE_NOT_SUBMITTED"
    assert batch["automatic_retry"] is False
    assert batch["max_submissions"] == 1
    assert len(manifest_sha) == 64
    assert files_map["f42_mixed_uel.for"].upper() == FROZEN_UEL_CE8_SHA256
    assert batch["jobs"][0]["id"] == JOB_ID
    assert batch["jobs"][0]["cpus"] == 1
    assert batch["jobs"][0]["memory_gb"] == 16
    assert batch["jobs"][0]["walltime_hours"] == 8
    assert "strict all-outer raw healing >= -1e-6" in batch["acceptance"][JOB_ID]

    pbs_txt = (PKG_DIR / f"submit_{JOB_ID}.pbs").read_text(encoding="utf-8")
    assert f"#PBS -N {JOB_ID}" in pbs_txt
    assert "#PBS -m abe" in pbs_txt
    assert "job_notifications.sh" in pbs_txt
    assert "notification_install_terminal_trap" in pbs_txt
    assert "notify_start" in pbs_txt
    assert "--no-anderson" in pbs_txt
    assert "--max-outer 140" in pbs_txt

    dry_json = REPO_ROOT / "results/validation/method_c_f1642_package_dry_run_validation.json"
    assert dry_json.is_file()
    dry = json.loads(dry_json.read_text(encoding="utf-8"))
    assert dry["solver_runs_executed"] == 0
    assert dry["datachecks_executed"] == 0
    assert dry["pbs_submissions"] == 0
    assert dry["dry_run_checks"]["mode1_gate_schema_valid"] is True
    assert dry["dry_run_checks"]["umatelem_sdv_verified_all_decks"] is True

    md_report = REPO_ROOT / "docs/validation/METHOD_C_F1642_PACKAGE_BUILD_AND_DRY_RUN_REPORT.md"
    assert md_report.is_file()
    md_txt = md_report.read_text(encoding="utf-8")
    assert "87.90" in md_txt and "6693" in md_txt and "1302" in md_txt and "UMATELEM" in md_txt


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

    rebuild_dir = tmp_path / "rebuild_295"
    build_package(pkg_dir=rebuild_dir, write_dry_run_report=False, write_md_report=False)

    expected_files = sorted(p.name for p in PKG_DIR.iterdir() if p.is_file())
    rebuilt_files = sorted(p.name for p in rebuild_dir.iterdir() if p.is_file())
    assert rebuilt_files == expected_files
    assert len(expected_files) == 18
    assert not (PKG_DIR / "__pycache__").exists()
    assert not (rebuild_dir / "__pycache__").exists()
    for fname in expected_files:
        assert (rebuild_dir / fname).read_bytes() == (PKG_DIR / fname).read_bytes(), (
            f"Rebuild byte mismatch for {fname}"
        )
